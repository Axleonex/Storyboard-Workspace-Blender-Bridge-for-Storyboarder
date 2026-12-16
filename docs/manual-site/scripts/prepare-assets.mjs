import { copyFile, mkdir, readFile } from 'node:fs/promises';

const projectDist = new URL('../../../dist/', import.meta.url);
const downloads = new URL('../public/downloads/', import.meta.url);
const manual = JSON.parse(await readFile(new URL('../package.json', import.meta.url), 'utf8'));

await mkdir(downloads, { recursive: true });
for (const suffix of ['', '-legacy']) {
  const name = `storyboarder_workspace-${manual.version}${suffix}.zip`;
  try {
    await copyFile(new URL(name, projectDist), new URL(name, downloads));
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    throw new Error(`Run python scripts/build_extension.py from the repository root to create ${name}.`);
  }
}
