import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';

export const name = 'porodox-preza';
export const PACKAGE_NAME = 'porodox-preza';

export function resolvePorodoxPrezaSkillRoot(profileBaseUrl) {
  if (!profileBaseUrl) {
    throw new Error('porodox-preza: missing DSH profile baseUrl for package resolution');
  }
  let manifestPath;
  try {
    manifestPath = createRequire(profileBaseUrl).resolve(`${PACKAGE_NAME}/package.json`);
  } catch (error) {
    throw new Error(
      `porodox-preza: cannot resolve ${PACKAGE_NAME}/package.json from the DSH profile`,
      { cause: error },
    );
  }
  return join(dirname(manifestPath), 'skills');
}
