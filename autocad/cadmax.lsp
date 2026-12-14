;; CadMax Check | Full AutoCAD for Windows, Unicode AutoLISP
;; APPLOAD this file, select block references on the Model tab, run CADMAXEXPORT.
(vl-load-com)

(defun cadmax:preflight ()
  (cond
    ((/= 1 (getvar "TILEMODE")) "Switch to the Model tab.")
    ((or (= 1 (getvar "BLOCKEDITOR")) (not (member (getvar "REFEDITNAME") '(nil ""))))
     "Finish editing the block or reference first.")
    ((/= 4 (getvar "INSUNITS")) "A millimetre drawing with INSUNITS = 4 is required.")
    ((not (member (getvar "LISPSYS") '(1 2)))
     "Use the Unicode AutoLISP engine (LISPSYS 1 or 2) and restart AutoCAD.")))

(defun cadmax:decimal (value / s)
  ;; Specify decimal mode and precision without changing the drawing's DIMZIN.
  (setq s (vl-string-translate "," "." (rtos value 2 8)))
  (cond
    ((member s '("" "." "-" "-.")) "0")
    ((= "." (substr s 1 1)) (strcat "0" s))
    ((= "-." (substr s 1 2)) (strcat "-0" (substr s 2)))
    (t s)))

(defun cadmax:quote (s / result pos)
  (setq result "\"")
  (while (setq pos (vl-string-search "\"" s))
    (setq result (strcat result (if (zerop pos) "" (substr s 1 pos)) "\"\"")
          s (substr s (+ pos 2))))
  (strcat result s "\""))

(defun cadmax:footprint (name lo hi / width depth x y)
  (setq width (- (car hi) (car lo))
        depth (- (cadr hi) (cadr lo))
        x (+ (car lo) (/ width 2.0))
        y (+ (cadr lo) (/ depth 2.0)))
  (cond
    ((= "" (vl-string-trim " \t\r\n" name)) (list "Empty block name."))
    ((vl-some '(lambda (n) (or (< n 32) (and (>= n 127) (<= n 159))))
              (vl-string->list name))
     (list "Remove control characters from the block name."))
    ((>= (max (abs x) (abs y) width depth) 1.0e12)
     (list (strcat name " exceeds the CSV numeric range.")))
    ((or (< width 1.0e-8) (< depth 1.0e-8))
     (list (strcat name " has no measurable XY area.")))
    (t
      (strcat (cadmax:quote name) ","
              (cadmax:decimal x) "," (cadmax:decimal y) ","
              (cadmax:decimal width) "," (cadmax:decimal depth)))))

;; A straight, zero-width outline can be measured without ActiveX. Never
;; approximate a curve by its endpoints or ignore a nested object.
(defun cadmax:vertices (data / kind pts pair)
  (setq kind (cdr (assoc 0 data)))
  (cond
    ((or (not (equal '(0.0 0.0 1.0) (cdr (assoc 210 data)) 1e-12))
         (= 1 (cdr (assoc 60 data)))) nil)
    ((= "LINE" kind) (list (cdr (assoc 10 data)) (cdr (assoc 11 data))))
    ((and (= "LWPOLYLINE" kind)
          (not (vl-some '(lambda (a) (and (member (car a) '(40 41 42 43))
                                           (not (zerop (cdr a))))) data)))
     (foreach pair data (if (= 10 (car pair)) (setq pts (cons (cdr pair) pts))))
     pts)))

(defun cadmax:linear-row (ref block / base ins sx sy angle-rad co sn e data pts pt dx dy x y lo hi ok)
  (setq base (cdr (assoc 10 block))
        ins (cdr (assoc 10 ref))
        sx (cdr (assoc 41 ref)) sy (cdr (assoc 42 ref))
        angle-rad (cdr (assoc 50 ref))
        co (cos angle-rad) sn (sin angle-rad)
        e (cdr (assoc -2 block))
        ok (and (equal '(0.0 0.0 1.0) (cdr (assoc 210 ref)) 1e-12)
                (/= 1 (cdr (assoc 66 ref)))
                (/= "*" (substr (cdr (assoc 2 ref)) 1 1))))
  (while (and ok e)
    (setq data (entget e))
    (cond
      ((= "ENDBLK" (cdr (assoc 0 data))) (setq e nil))
      ((setq pts (cadmax:vertices data))
       (foreach pt pts
         ;; Subtract the block base before applying signed scales and rotation.
         (setq dx (* sx (- (car pt) (car base)))
               dy (* sy (- (cadr pt) (cadr base)))
               x (+ (car ins) (- (* co dx) (* sn dy)))
               y (+ (cadr ins) (* sn dx) (* co dy))
               lo (if lo (list (min x (car lo)) (min y (cadr lo))) (list x y))
               hi (if hi (list (max x (car hi)) (max y (cadr hi))) (list x y))))
       (setq e (entnext e)))
      (t (setq ok nil))))
  (if (and ok lo hi) (cadmax:footprint (cdr (assoc 2 ref)) lo hi)))

(defun cadmax:desktop-row (entity / obj lo hi)
  (setq obj (vlax-ename->vla-object entity))
  (vla-GetBoundingBox obj 'lo 'hi)
  (cadmax:footprint (vla-get-EffectiveName obj)
                    (vlax-safearray->list lo) (vlax-safearray->list hi)))

;; A row is a CSV string. A one-item list carries a validation failure.
(defun cadmax:row (entity / data block flags result)
  (setq data (entget entity))
  (cond
    ((or (/= "INSERT" (cdr (assoc 0 data)))
         (equal 1 (cdr (assoc 67 data))))
     (list "Select only block references on the Model tab."))
    ((or (and (assoc 70 data) (> (cdr (assoc 70 data)) 1))
         (and (assoc 71 data) (> (cdr (assoc 71 data)) 1)))
     (list "Select individual references instead of MINSERT arrays."))
    (t
      (setq block (tblsearch "BLOCK" (cdr (assoc 2 data)))
            flags (cdr (assoc 70 block)))
      (if (or (null flags) (/= 0 (logand flags 12)))
        (list "Missing block definition or external reference.")
        (progn
          (setq result (vl-catch-all-apply 'cadmax:desktop-row (list entity)))
          (cond
            ((not (vl-catch-all-error-p result)) result)
            ((wcmatch (strcase (vl-catch-all-error-message result)) "*CANCEL*,*QUIT*,*BREAK*")
             (list "Export cancelled."))
            ((cadmax:linear-row data block))
            (t (list (strcat "Cannot measure block at handle " (cdr (assoc 5 data))
                 ". Check the reference in desktop AutoCAD with ActiveX. "
                 (vl-catch-all-error-message result))))))))))

(defun cadmax:write (ss stream / index row problem)
  (write-line "name,x_mm,y_mm,width_mm,depth_mm" stream)
  (setq index 0)
  (while (and (null problem) (< index (sslength ss)))
    ;; Real-valued indices also work for selection sets larger than 32767.
    (setq row (vl-catch-all-apply 'cadmax:row (list (ssname ss (float index))))
          index (1+ index))
    (cond
      ((vl-catch-all-error-p row) (setq problem (vl-catch-all-error-message row)))
      ((null row) (setq problem "No measurements returned."))
      ((listp row) (setq problem (car row)))
      (t (write-line row stream))))
  (if problem (strcat "Selection item " (itoa index) ". " problem)))

;; A typed response of exactly 132 characters may have been cut off by getstring.
;; A dialog returns the entire path. Cancel and blank input both return nil.
(defun cadmax:destination (raw typed / path)
  (cond
    ((null raw) nil)
    ((and typed (>= (strlen raw) 132))
     (list "Path may be truncated. Enter fewer than 132 characters or use the Save dialog."))
    (t
     (setq path (if typed (vl-string-trim " \"" raw) raw))
     (if (/= "" path) path))))

(defun cadmax:csv-path-p (path / s rest n)
  (and (= 'STR (type path))
       (setq s (vl-string-translate "\\" "/" path))
       (equal ".CSV" (strcase (cond ((vl-filename-extension path)) (t ""))))
       ;; Only a drive letter can be followed by a colon. Reject reserved
       ;; Windows filename characters in either a local or a network path.
       (not (vl-string-search ":" s 2))
       (not (vl-some '(lambda (c) (or (< c 32) (member c '(34 42 60 62 63 124))))
                     (vl-string->list s)))
       (or (wcmatch s "@:/*")
           (and (= "//" (substr s 1 2))
                (setq rest (substr s 3))
                (setq n (vl-string-search "/" rest)) (> n 0)
                (not (member (substr rest 1 n) '("." "?")))
                (setq rest (substr rest (+ n 2)))
                (setq n (vl-string-search "/" rest)) (> n 0)))))

(defun cadmax:failure (msg)
  (if (wcmatch (strcase msg) "*CANCEL*,*QUIT*,*BREAK*")
    (princ "\nExport cancelled.")
    (princ (strcat "\nCADMAXEXPORT stopped. " msg)))
  (princ))

;; Use an absolute path for noninteractive calls. Only a complete new CSV
;; is published. vl-file-rename also refuses a destination created mid-export.
(defun cadmax:export (ss path / *error* temp stream problem)
  (defun *error* (msg)
    (if stream (vl-catch-all-apply 'close (list stream)))
    (if temp (vl-catch-all-apply 'vl-file-delete (list temp)))
    (cadmax:failure msg))
  (cond
    ((setq problem (cadmax:preflight)) (prompt (strcat "\n" problem)))
    ((or (null ss) (zerop (sslength ss))) (prompt "\nNo references selected."))
    ((not (cadmax:csv-path-p path))
     (prompt "\nChoose a new .csv file with a full path."))
    ((findfile path) (prompt "\nFile already exists. Choose a new name."))
    ((not (setq temp (vl-filename-mktemp "cmchk" (vl-filename-directory path) ".tmp")))
     (prompt "\nCould not reserve a temporary file."))
    (t
      (if (setq stream (open temp "w" "utf8"))
        (progn
          (setq problem (cadmax:write ss stream))
          (close stream)
          (setq stream nil))
        (setq problem "Could not open the temporary file."))
      (if (and (null problem) (vl-file-rename temp path))
        (progn
          (setq temp nil)
          (prompt (strcat "\nExported " (itoa (sslength ss)) " block(s) to " path))
          T)
        (progn
          (vl-file-delete temp)
          (prompt (strcat "\nExport stopped. "
                          (if problem problem "Could not create a new CSV at this path."))))))))

(defun c:CADMAXEXPORT (/ *error* ss typed path problem)
  (defun *error* (msg) (cadmax:failure msg))
  (cond
    ((setq problem (cadmax:preflight)) (prompt (strcat "\n" problem)))
    (t
      (if (not (and (= 1 (getvar "PICKFIRST")) (setq ss (ssget "_I"))))
        (progn
          (prompt "\nSelect block references to export.")
          (setq ss (ssget))))
      (if ss
        (setq typed (= 0 (getvar "FILEDIA"))
              path (cadmax:destination
                     (if typed
                       (getstring T "\nFull path for new .csv file: ")
                       (getfiled "New CadMax CSV" "cad.csv" "csv" 129))
                     typed)))
      (cond
        ((null path) (prompt "\nExport cancelled."))
        ((listp path) (prompt (strcat "\n" (car path))))
        (t (cadmax:export ss path)))))
  (princ))

(princ "\nCadMax Check loaded. Run CADMAXEXPORT on the Model tab.")
(princ)
