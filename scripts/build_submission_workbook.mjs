import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "/opt/codex/runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs";

const root = process.cwd();
const outPath = `${root}/Bangladesh_Crop_Research_Evidence.xlsx`;
const experiment = JSON.parse(await fs.readFile(`${root}/results/research_v2/experiment_log.json`, "utf8"));
const recMetrics = experiment.recommendation.locked_test_metrics;
const yieldModes = experiment.yield.feature_modes;
const exAnteLocked = yieldModes.ex_ante.locked_test_metrics;
const exAnteExternal = yieldModes.ex_ante.external_metrics;
const weatherLocked = yieldModes.weather_only_hindcast.locked_test_metrics;
const combinedLocked = yieldModes.combined_hindcast.locked_test_metrics;

function parseCsv(text) {
  const rows = []; let row = []; let cell = ""; let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ',') { row.push(cell); cell = ""; }
    else if (ch === '\n') { row.push(cell.replace(/\r$/, "")); rows.push(row); row = []; cell = ""; }
    else cell += ch;
  }
  if (cell.length || row.length) { row.push(cell); rows.push(row); }
  return rows.filter(r => r.some(v => v !== ""));
}

async function csv(path) { return parseCsv(await fs.readFile(`${root}/${path}`, "utf8")); }
function typed(rows) {
  return rows.map((r, ri) => r.map(v => {
    if (ri === 0 || v === "") return v === "" ? null : v;
    if (/^-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(v)) return Number(v);
    if (v === "True" || v === "true") return true;
    if (v === "False" || v === "false") return false;
    return v;
  }));
}

const wb = Workbook.create();
const navy = "#173B2A", green = "#2E7D52", pale = "#EAF3ED", amber = "#FFF2CC", red = "#FCE8E6";
const font = "Arial";

function title(sheet, text, subtitle, endCol = "H") {
  sheet.showGridLines = false;
  sheet.getRange(`A2:${endCol}2`).merge(); sheet.getRange("A2").values = [[text]];
  sheet.getRange("A2").format = { font: { name: font, size: 16, bold: true, color: navy } };
  sheet.getRange(`A3:${endCol}3`).merge(); sheet.getRange("A3").values = [[subtitle]];
  sheet.getRange("A3").format = { font: { name: font, size: 10, italic: true, color: "#52665B" } };
  sheet.getRange(`A4:${endCol}4`).format.borders = { bottom: { style: "thin", color: green } };
}
function styleTable(sheet, address, name) {
  const table = sheet.tables.add(address, true, name); table.style = "TableStyleMedium4";
  const used = sheet.getRange(address); used.format.font = { name: font, size: 9 };
  table.getHeaderRowRange().format = { fill: navy, font: { name: font, size: 9, bold: true, color: "#FFFFFF" }, wrapText: true, horizontalAlignment: "center", verticalAlignment: "center" };
  return table;
}
function addCsvSheet(name, path, tableName, widths = null) {
  return csv(path).then(raw => {
    const rows = typed(raw); const s = wb.worksheets.add(name); s.showGridLines = false;
    s.getRange("A1").write(rows); const endCol = colName(rows[0].length); const endRow = rows.length;
    styleTable(s, `A1:${endCol}${endRow}`, tableName); s.freezePanes.freezeRows(1);
    s.getUsedRange().format.verticalAlignment = "center"; s.getUsedRange().format.autofitColumns();
    for (let c = 0; c < rows[0].length; c++) s.getCell(0, c).format.rowHeight = 32;
    if (widths) Object.entries(widths).forEach(([col, width]) => s.getRange(`${col}:${col}`).format.columnWidth = width);
    return s;
  });
}
function colName(n) { let out = ""; while (n) { n--; out = String.fromCharCode(65 + n % 26) + out; n = Math.floor(n / 26); } return out; }

const summary = wb.worksheets.add("Summary"); summary.tabColor = navy; title(summary,
  "Bangladesh Crop Recommendation & Yield Forecasting",
  "Submission evidence workbook | five crops | district panel | generated from reproducible outputs", "L");
summary.getRange("A6:D6").values = [["DATA COVERAGE", null, null, null]];
summary.getRange("A6:D6").format = { fill: navy, font: { name: font, bold: true, color: "#FFFFFF" } };
summary.getRange("A7:B12").values = [
  ["Structural records", 3840], ["Usable yield records", 3718], ["Districts", 64],
  ["Crops", 5], ["Harvest years", "2014–2025"], ["BBS controls passed", "55 of 60"]
];
summary.getRange("A7:A12").format.font = { name: font, bold: true, color: navy };
summary.getRange("B7:B12").format = { fill: pale, font: { name: font, bold: true, color: navy } };
summary.getRange("F6:I6").values = [["LOCKED / TEMPORAL PERFORMANCE", null, null, null]];
summary.getRange("F6:I6").format = { fill: navy, font: { name: font, bold: true, color: "#FFFFFF" } };
summary.getRange("F7:I12").values = [
  ["Evaluation", "MAE (t/ha)", "RMSE (t/ha)", "R²"],
  ["Strict forecast — locked 2024", exAnteLocked.mae, exAnteLocked.rmse, exAnteLocked.r2],
  ["Strict forecast — external 2025", exAnteExternal.mae, exAnteExternal.rmse, exAnteExternal.r2],
  ["Weather-only hindcast — 2024", weatherLocked.mae, weatherLocked.rmse, weatherLocked.r2],
  ["Combined hindcast — 2024", combinedLocked.mae, combinedLocked.rmse, combinedLocked.r2],
  ["Recommendation — unseen districts", `Accuracy ${(100*recMetrics.accuracy).toFixed(1)}%`, `Balanced ${(100*recMetrics.balanced_accuracy).toFixed(1)}%`, `Macro-F1 ${recMetrics.macro_f1.toFixed(3)}`]
];
summary.getRange("F7:I7").format = { fill: green, font: { name: font, bold: true, color: "#FFFFFF" }, horizontalAlignment: "center" };
summary.getRange("G8:I11").format.numberFormat = "0.000";
summary.getRange("A15:L15").merge(); summary.getRange("A15").values = [["RESEARCH INTERPRETATION"]];
summary.getRange("A15").format = { fill: navy, font: { name: font, bold: true, color: "#FFFFFF" } };
summary.getRange("A16:L18").merge(); summary.getRange("A16").values = [["The system is a reproducible academic prototype, not an approved government advisory service. Crop-level weaknesses (especially 2024 potato and 2025 maize), five BBS source-table reconciliation flags, national rather than district-specific crop calendars, and the need for prospective field validation must be disclosed. BBS, BARC, NASA POWER and SoilGrids source archives are included."]];
summary.getRange("A16").format = { fill: amber, font: { name: font, size: 10, color: "#5E4A00" }, wrapText: true, verticalAlignment: "center" };
summary.getRange("A20:D25").values = [
  ["Evidence location", "Purpose", "Status", "Action"],
  ["Yield Data", "Canonical modelling panel", "Complete structure", "Use filters"],
  ["BBS Reconciliation", "National control checks", "5 REVIEW", "Inspect flagged rows"],
  ["Model Selection", "Baselines and ML comparison", "Chronological", "Compare RMSE"],
  ["Crop Metrics", "Per-crop error and coverage", "Reported", "Discuss weaknesses"],
  ["Variable Dictionary", "Units, level, source, timing", "Documented", "Cite in methods"]
];
styleTable(summary, "A20:D25", "EvidenceIndex"); summary.getRange("C22").format.fill = red;
summary.getRange("A:L").format.font = { name: font, size: 10 }; summary.getRange("A:L").format.columnWidth = 15;
summary.getRange("A:A").format.columnWidth = 28; summary.getRange("B:B").format.columnWidth = 30;
summary.getRange("C:C").format.columnWidth = 18; summary.getRange("D:D").format.columnWidth = 22;
summary.getRange("F:F").format.columnWidth = 34;

await addCsvSheet("Yield Data", "data/processed/yield_canonical.csv", "YieldData", {A:18,B:16,C:16,D:14,E:12,F:14});
const qa = await addCsvSheet("BBS Reconciliation", "data/raw/bbs_extracted/bbs_national_reconciliation.csv", "BBSQA", {B:16,J:18});
qa.getRange("J2:J61").conditionalFormats.add("containsText", {text:"REVIEW", format:{fill:red,font:{bold:true,color:"#9C0006"}}});
qa.getRange("J2:J61").conditionalFormats.add("containsText", {text:"PASS", format:{fill:pale,font:{bold:true,color:green}}});
await addCsvSheet("Source Files", "data/raw/bbs_extracted/bbs_source_files.csv", "SourceFiles", {A:38,C:38,D:70});
const select = await addCsvSheet("Model Selection", "results/research_v2/yield_model_selection.csv", "ModelSelection", {B:32});
select.getRange("C2:G31").format.numberFormat = "0.000";
const chart = select.charts.add("bar", [select.getRange("B1:B7"), select.getRange("C1:C7")]);
chart.title = "Rolling-origin RMSE by model"; chart.titleTextStyle.typeface = font; chart.hasLegend = false;
chart.xAxis = { axisType:"textAxis", textStyle:{typeface:font,fontSize:9} }; chart.yAxis = { numberFormatCode:"0.0", numberFormatSourceLinked:false, textStyle:{typeface:font} };
chart.setPosition("I2", "P18");
await addCsvSheet("Crop Metrics", "results/research_v2/yield_metrics_by_crop.csv", "CropMetrics", {A:24,B:16});
await addCsvSheet("National Results", "results/research_v2/yield_national_weighted_summary.csv", "NationalResults", {A:24,B:16});
await addCsvSheet("2026 National Scenario", "results/research_v2/national_2026_deployment_scenario.csv", "NationalScenario2026", {B:16,H:46});
await addCsvSheet("Recommendation Models", "results/research_v2/recommendation_model_selection.csv", "RecommendationModels", {A:30});
await addCsvSheet("Recommendation SHAP", "results/research_v2/recommendation_shap_global.csv", "RecommendationSHAP", {A:34});
await addCsvSheet("Yield SHAP", "results/research_v2/yield_ex_ante_shap_global.csv", "YieldSHAP", {A:34});
await addCsvSheet("Variable Dictionary", "data/processed/variable_dictionary.csv", "VariableDictionary", {A:28,B:18,C:34,D:18,E:28,F:34,G:30,H:45});

wb.recalculate();
const inspect = await wb.inspect({kind:"sheet,table",maxChars:5000,tableMaxRows:3,tableMaxCols:5});
console.log(inspect.ndjson);
const formulaErrors = await wb.inspect({
  kind:"match",
  searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options:{useRegex:true,maxResults:300},
  summary:"final formula error scan"
});
console.log(formulaErrors.ndjson);
const preview = await wb.render({sheetName:"Summary",autoCrop:"all",scale:1,format:"png"});
await fs.mkdir(`${root}/tmp`, {recursive:true});
await fs.writeFile(`${root}/tmp/submission_workbook_preview.png`, new Uint8Array(await preview.arrayBuffer()));
const blob = await SpreadsheetFile.exportXlsx(wb); await blob.save(outPath);
console.log(outPath);
