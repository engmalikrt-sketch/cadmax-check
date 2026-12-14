;; CadMax Check | Full AutoCAD for Windows, Unicode AutoLISP
;; APPLOAD this file, select block references on the Model tab, run CADMAXEXPORT.
(vl-load-com)

(defun cadmax:preflight ()
  (cond
    ((/= 1 (getvar "TILEMODE")) "Switch to the Model tab.")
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

(defun cadmax:footprint (name lo hi / width depth)
  (setq width (- (car hi) (car lo))
        depth (- (cadr hi) (cadr lo)))
  (cond
    ((= "" (vl-string-trim " \t\r\n" name)) (list "Empty block name."))
    ((or (< width 1.0e-8) (< depth 1.0e-8))
     (list (strcat name " has no measurable XY area.")))
    (t
      (strcat (cadmax:quote name) ","
              (cadmax:decimal (+ (car lo) (/ width 2.0))) ","
              (cadmax:decimal (+ (cadr lo) (/ depth 2.0))) ","
              (cadmax:decimal width) "," (cadmax:decimal depth)))))

;; A row is a CSV string. A one-item list carries a validation failure.
(defun cadmax:row (entity / data flags obj lo hi)
  (setq data (entget entity))
  (cond
    ((or (/= "INSERT" (cdr (assoc 0 data)))
         (equal 1 (cdr (assoc 67 data))))
     (list "Select only block references on the Model tab."))
    ((or (and (assoc 70 data) (> (cdr (assoc 70 data)) 1))
         (and (assoc 71 data) (> (cdr (assoc 71 data)) 1)))
     (list "Select individual references instead of MINSERT arrays."))
    (t
      (setq flags (cdr (assoc 70 (tblsearch "BLOCK" (cdr (assoc 2 data))))))
      (if (or (null flags) (/= 0 (logand flags 12)))
        (list "Missing block definition or external reference.")
        (progn
          (setq obj (vlax-ename->vla-object entity))
          ;; GetBoundingBox returns axis-aligned world coordinates, even in a UCS.
          (vla-GetBoundingBox obj 'lo 'hi)
          (cadmax:footprint (vla-get-EffectiveName obj)
                            (vlax-safearray->list lo)
                            (vlax-safearray->list hi)))))))

(defun cadmax:write (ss stream / index row problem)
  (write-line "name,x_mm,y_mm,width_mm,depth_mm" stream)
  (setq index 0)
  (while (and (null problem) (< index (sslength ss)))
    ;; Real-valued indices also work for selection sets larger than 32767.
    (setq row (vl-catch-all-apply 'cadmax:row (list (ssname ss (float index))))
          index (1+ index))
    (cond
      ((vl-catch-all-error-p row) (setq problem (vl-catch-all-error-message row)))
      ((listp row) (setq problem (car row)))
      (t (write-line row stream))))
  (if problem (strcat "Selection item " (itoa index) ". " problem)))

;; Use an absolute path for noninteractive calls. Only a complete new CSV
;; is published. vl-file-rename also refuses a destination created mid-export.
(defun cadmax:export (ss path / *error* temp stream problem)
  (defun *error* (msg)
    (if stream (vl-catch-all-apply 'close (list stream)))
    (if temp (vl-catch-all-apply 'vl-file-delete (list temp)))
    (princ (strcat "\nCADMAXEXPORT stopped. " msg))
    (princ))
  (cond
    ((setq problem (cadmax:preflight)) (prompt (strcat "\n" problem)))
    ((or (null ss) (zerop (sslength ss))) (prompt "\nNo references selected."))
    ((or (null path) (not (vl-filename-directory path))
         (not (vl-filename-extension path))
         (/= ".CSV" (strcase (vl-filename-extension path))))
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

(defun c:CADMAXEXPORT (/ ss path problem)
  (cond
    ((setq problem (cadmax:preflight)) (prompt (strcat "\n" problem)))
    (t
      (if (not (setq ss (ssget "_I")))
        (progn
          (prompt "\nSelect block references to export.")
          (setq ss (ssget))))
      (if (and ss (setq path (getfiled "New CadMax CSV" "cad.csv" "csv" 129)))
        (cadmax:export ss path)
        (prompt "\nExport cancelled."))))
  (princ))

(princ "\nCadMax Check loaded. Run CADMAXEXPORT on the Model tab.")
(princ)
