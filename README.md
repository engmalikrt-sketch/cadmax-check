# CadMax Check

Compare the plan footprint of an AutoCAD block with the corresponding geometry in 3ds Max. Select the items you want to check and open an offline HTML report with both outlines drawn at the same scale.

For example, the sample kitchen island measures 2,400 × 900 mm in the drawing and 2,100 × 1,000 mm in the model. Its centre also moved 100 mm along X. The report shows all three differences and leaves the decision about which version is correct to the designer.

**Windows** · [MIT License](LICENSE)

## Check a project

Keep the extracted project folder together. The Max comparison uses its own Python runtime and the adjacent `cadmax_check` folder. No packages or online services are required.

1. **Choose a pair.** Use the same name on a block reference and its corresponding geometry node. AutoCAD uses the effective block name, including for dynamic blocks. Start with one instance of each name.
2. **In full AutoCAD for Windows**, use the Model tab of a millimetre drawing. This exporter checks for `INSUNITS=4` and Unicode AutoLISP (`LISPSYS=1` or `2`). Use `APPLOAD` to load [autocad/cadmax.lsp](autocad/cadmax.lsp). Run **CADMAXEXPORT**, select the blocks and save to a new CSV file.
3. **In 3ds Max**, select the corresponding geometry at the frame you want to check. Choose **Scripting → Run Script** and run [max/compare_selection.py](max/compare_selection.py). Choose the CSV from step 2.
4. **Choose the check.** Use **Yes** for size and centre position when both files share an origin and axes. Use **No** for size only when the origins differ. Both modes require corresponding X and Y directions. Save to a new HTML file. It opens in your browser.
5. **Read the report.** Select **Review** to isolate findings. Choose an object to compare the solid AutoCAD outline with the dashed 3ds Max outline. Crosses mark the centres. Each difference is the Max value minus the CAD value, in millimetres. The in-app tolerance is 1 mm on each checked axis.

The scripts leave the source geometry alone. Neither export changes units, saves a project or starts a render. Output paths must be new. Keep the CSV and reports private when names or measurements identify a project. Treat untrusted CSV names as text when importing into a spreadsheet.

## Try the sample or automate checks

With Python 3.10 or later, run this from the project folder.

```shell
python cadmax.py examples/plan.csv examples/scene.csv --position --html demo.html --json demo.json
```

Open `demo.html`. The synthetic example contains **nine names**. Four match, two differ, one is repeated and two appear on only one side. Exit code **1** is expected. Use new output names on subsequent runs.

To compare separate exports, use [max/export_selection.py](max/export_selection.py) in 3ds Max to save a second CSV. Then run the command below with your paths.

```shell
python cadmax.py plan.csv scene.csv --tolerance 0.5 --html sizes.html
```

| Option | Effect |
| --- | --- |
| `--position` | Add centre X and Y to width and depth. Omit to align centres for the overlay. |
| `--tolerance MM` | Allow an absolute difference up to and including this number on each axis. Default 1. |
| `--html FILE.html` | Create an interactive offline report. Printing includes all results. |
| `--json FILE.json` | Write the input rows, signed differences, failing axes and counts for automation. |

Exit code **0** means every name matched within tolerance. **1** means at least one name needs review. **2** signals a problem with the inputs, options or output paths.

## Measurement rules

- The sizing check measures axis-aligned world bounds. Width is the X span and depth is the Y span. A rotation can change both. X and Y record the centre of those bounds, independent of the pivot or insertion point.
- The exporter uses the drawing’s millimetre convention and converts Max system units to millimetres. Verify one known dimension before trusting a new drawing or scene. A unit label alone cannot detect incorrectly scaled geometry.
- Dimensions represent the whole selected object. A projecting handle, accessory or attribute can change the result. Compare equivalent geometry in each app. Height, contour shape, materials and internal construction are outside this check.
- Export individual block references in model space. Xrefs, multi-insert arrays and mixed selections are unsupported. In Max, select individual geometry nodes. Group heads, cameras, targets and zero-area XY bounds are rejected.
- Names are trimmed, Unicode-normalized and compared without case. If a name occurs more than once on either side, every instance is retained and the name is marked **Duplicate**. Export one instance at a time to resolve it. A missing name means it was absent from that selection.
- Very large world coordinates can reduce precision in 3ds Max. Review small differences against a known length and set a suitable tolerance in the command-line tool.

### CSV format

Use UTF-8, optionally with a BOM. Include this header in order, then one row per object. Use decimal points, up to 12 integer and 8 fractional digits, positive width and depth, and no control characters in names.

```csv
name,x_mm,y_mm,width_mm,depth_mm
"Desk, east",2400,1650,1500,650
```

### Verification

Run `python -m unittest discover -s tests -v` for the comparison, file handling and simulated Max dialog tests. For native geometry verification, run `3dsmaxbatch.exe tests/max_batch.py` in an empty batch process from the repository root. The test constructs and rotates one box, checks the measurements and creates a temporary report.

The local review used 3ds Max 2027 Batch. In AutoCAD, the footprint calculations and CSV formatting were checked with synthetic coordinates. Full block selection, dynamic references and the save dialog still need an end-to-end test. The interactive Max dialogs were tested with simulated choices.

For a manual acceptance check, use a disposable millimetre drawing with a 1,200 × 600 mm rectangular block named `Check-01`, centred at (250, −180). Use equivalent Max geometry with that name and centre. Verify a match, then rotate the Max object 90° about its centre. The expected changes are −600 mm in width and +600 mm in depth, with the centre unchanged.
