# CadMax Check

Compare the plan footprint of an AutoCAD block with the corresponding geometry in 3ds Max. Select the items you want to check and open an offline HTML report with both outlines drawn at the same scale.

For example, the sample kitchen island measures 2,400 × 900 mm in the drawing and 2,100 × 1,000 mm in the model. Its centre also moved 100 mm along X. The report shows all three differences and leaves the decision about which version is correct to the designer.

**v1.0.1** · Windows · [MIT License](LICENSE)

## Check a project

Keep the extracted project folder together. The Max comparison uses its own Python runtime and the adjacent `cadmax_check` folder. No packages or online services are required.

1. **Choose a pair.** Use the same name on a block reference and its corresponding geometry node. AutoCAD uses the effective block name, including for dynamic blocks. Start with one instance of each name.
2. **In full AutoCAD for Windows**, use the Model tab of a millimetre drawing. Finish any block or reference editing. This exporter checks for `INSUNITS=4` and Unicode AutoLISP (`LISPSYS=1` or `2`). Use `APPLOAD` to load [autocad/cadmax.lsp](autocad/cadmax.lsp). Run **CADMAXEXPORT**, select the blocks and save to a new CSV file. Preselection works with `PICKFIRST=1`. When `FILEDIA=0`, enter a full path such as `C:/Exports/plan.csv` in an existing directory. Keep typed responses under 132 characters to avoid truncation. Press Enter at an empty path prompt to cancel.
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
- Dimensions use the bounds reported by each application. A projecting handle, accessory or attribute can change the result. Rotated or curved geometry can have conservative bounds. Compare equivalent geometry in each app. Height, contour shape, materials and internal construction are outside this check.
- Desktop AutoCAD uses ActiveX for block bounds and effective names. When ActiveX is unavailable, the exporter can measure simple named XY blocks made of lines and straight, zero-width lightweight polylines. It accounts for the block base point, rotation and signed X/Y scales. Use desktop AutoCAD for dynamic, curved, nested or attributed blocks. If a selected item cannot be measured, the whole export stops without publishing a partial CSV.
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

For v1.0.1, AutoCAD MCP supplied effective names and bounds for nine dynamic references and one static reference. The exporter’s row calculations matched all 40 centre and size values within 0.00000001 mm. Selection and path responses were simulated. The desktop APPLOAD and Save dialogs and the complete dynamic block export still need an end-to-end check.

The v1.0.0 checks used AutoCAD 2027 Core Console and 3ds Max 2027 Batch. The AutoCAD checks ran the exporter source as script expressions, including preselection, window selection, path input, cancellation, unit checks and file protection. Max dialog choices were simulated.

To check how AutoCAD processes typed paths and dialog responses, load [tests/autocad_paths.lsp](tests/autocad_paths.lsp) after the exporter. Look for both pass messages on the command line. These tests supply responses directly and never open dialogs or write files.

For a dynamic block check, use two instances of the same block with different adjusted widths in a disposable drawing. Check for their shared effective name, individual centres and distinct widths in the CSV. The report should flag the repeated name as **Duplicate** and retain both rows.

For a manual acceptance check, use a disposable millimetre drawing with a 1,200 × 600 mm rectangular block named `Check-01`, centred at (250, −180). Use equivalent Max geometry with that name and centre. Verify a match, then rotate the Max object 90° about its centre. The expected changes are −600 mm in width and +600 mm in depth, with the centre unchanged.

### Reproduce the six-block export test

In a disposable model-space drawing, use closed rectangular polylines with the block base at the centre. Insert these references in millimetres. The two `Check-01` entries share one definition.

| Block | Centre X, Y | Local width × depth | Rotation | X, Y scales |
| --- | --- | --- | --- | --- |
| Check-01 | 250, −180 | 1200 × 600 | 0° | 1, 1 |
| Check-01 | −1500, 750 | 1200 × 600 | 0° | 1, 1 |
| Check-90 | 1850, −180 | 1200 × 600 | 90° | 1, 1 |
| Scale-01 | 600, 1250 | 600 × 300 | 0° | 2, 1.5 |
| مكتب 01 | 2400, 1250 | 1500 × 650 | 0° | 1, 1 |
| Kitchen island | 1700, 2800 | 2400 × 900 | 0° | 1, 1 |

Export all six using `CADMAXEXPORT`. Set the `CADMAX_AUTOCAD_CSV` environment variable to the exported path, then run the tests. The native integration test checks all six records in any order to 0.001 mm. It skips when the variable is absent.
