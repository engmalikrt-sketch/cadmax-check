;; Load after autocad/cadmax.lsp. No dialog, selection or file access.
(defun cadmax:test-destination (/ stem short limit)
  (setq stem "1234567890123456789012345678901"
        short (strcat "C:/" stem stem stem stem ".csv")
        limit (strcat "C:/x" stem stem stem stem ".csv"))
  (and
    (null (cadmax:destination nil T))
    (null (cadmax:destination nil nil))
    (null (cadmax:destination "" nil))
    (null (cadmax:destination "  " T))
    (= "C:/New Plan.csv" (cadmax:destination " \"C:/New Plan.csv\" " T))
    (= 131 (strlen short))
    (= short (cadmax:destination short T))
    ;; A truncated response can end in .csv and look valid.
    (= 132 (strlen limit))
    (vl-consp (cadmax:destination limit T))
    (= limit (cadmax:destination limit nil))))

(defun cadmax:test-csv-paths ()
  (equal
    '(T T T T nil nil nil nil nil nil nil nil nil nil nil nil)
    (mapcar 'cadmax:csv-path-p
      '("C:/New Plan.csv" "C:\\Exports\\Desk.CSV" "//server/share/Plan.csv"
        "\\\\server\\share\\New Plan.csv" nil "" "plan.csv" "C:plan.csv"
        "//server/plan.csv" "//?/C:/plan.csv" "C:/plan.dwg" "C:/plan.csv.txt"
        "C:/plan*.csv" "C:/plan?.csv" "C:/plan.csv:other.csv" "C:/a|b.csv"))))

(princ (if (cadmax:test-destination) "\nDestination checks passed." "\nFAILED destination checks."))
(princ (if (cadmax:test-csv-paths) "\nCSV path checks passed." "\nFAILED CSV path checks."))
(princ)
