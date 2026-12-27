import { readFileSync } from 'node:fs';
import { Minimatch } from 'minimatch';

const { paths, patterns } = JSON.parse(readFileSync(0, 'utf8'));
const matches = patterns.map(group => {
  const matchers = group.map(pattern => new Minimatch(pattern, {
    dot: true, nocomment: true, nonegate: true, nocase: false,
  }));
  return paths.filter(path => matchers.some(matcher => matcher.match(path)));
});
process.stdout.write(JSON.stringify(matches));
