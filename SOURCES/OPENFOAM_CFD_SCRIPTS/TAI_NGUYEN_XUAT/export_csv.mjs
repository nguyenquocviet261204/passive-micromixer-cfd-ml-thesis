// Author typed scientific tables with Artifact Tool, then serialize RFC 4180 CSV.
// The runtime has no documented native CSV export, so no XLSX is added.
import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook } from '@oai/artifact-tool';

const [inputPath,outputPath] = process.argv.slice(2);
if (!inputPath || !outputPath) throw new Error('Usage: export_csv.mjs payload.json output_directory');
const payload = JSON.parse(await fs.readFile(inputPath,'utf8'));
function cell(value) {
  if (value === null) return '';
  const text = typeof value === 'boolean' ? (value ? 'TRUE' : 'FALSE') : String(value);
  return /[",\r\n]/.test(text) ? '"'+text.replaceAll('"','""')+'"' : text;
}
for (const table of payload.tables) {
  if (!/^[A-Z0-9_]+\.csv$/.test(table.name)) throw new Error('Unsafe output filename');
  const matrix = [table.columns,...table.rows];
  if (matrix.some(row=>row.length !== table.columns.length)) throw new Error('Nonrectangular table');
  const workbook = Workbook.create();
  const sheet = workbook.worksheets.add('Data');
  sheet.getRangeByIndexes(0,0,matrix.length,table.columns.length).values = matrix;
  workbook.recalculate();
  const actual = sheet.getRangeByIndexes(0,0,matrix.length,table.columns.length).values;
  for (let i=0;i<matrix.length;i++) {
    for (let j=0;j<matrix[i].length;j++) {
      const original=matrix[i][j], saved=actual[i][j];
      if (original !== saved && !(original===null && (saved===null || saved===''))) {
        throw new Error(`Typed value changed: ${table.name}, row ${i}, col ${j}`);
      }
    }
  }
  const csv = '\uFEFF'+actual.map(row=>row.map(cell).join(',')).join('\r\n')+'\r\n';
  await fs.writeFile(path.join(outputPath,table.name),csv,{encoding:'utf8',flag:'wx'});
  console.log(`CSV: ${table.name} (${table.rows.length} records)`);
}
