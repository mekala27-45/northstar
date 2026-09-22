const {spawnSync} = require('node:child_process');
const path = require('node:path');
const result = spawnSync(process.execPath, ['scripts/validate_palette.mjs'], {
  cwd: path.join(__dirname, '../web'), stdio: 'inherit',
});
process.exitCode = result.status ?? 1;
