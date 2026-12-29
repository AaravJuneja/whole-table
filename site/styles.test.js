import { expect, test } from 'bun:test';
import { readdirSync, readFileSync } from 'node:fs';

// Safari before 17.2 ignores rules written inside other rules, which leaves a poster as black shapes.
function nested(css) {
  const open = [];
  for (const [, head, brace] of css.replace(/\/\*[^]*?\*\//g, '').matchAll(/([^{};]*)([{};])/g)) {
    if (brace === '}') open.pop();
    if (brace !== '{') continue;
    if (open.includes('rule')) return head.trim();
    open.push(head.trim().startsWith('@') ? 'at' : 'rule');
  }
}

test('nested rules are found', () => {
  expect(nested('.a { color:red; .b { color:blue } }')).toBe('.b');
  expect(nested('.a { @media print { color:blue } }')).toBe('@media print');
  expect(nested('@media print { .a { color:red } .b { color:blue } }')).toBeUndefined();
});

for (const file of ['src/site.css', 'src/clubs.css', ...readdirSync('public/art').filter(f => f.endsWith('.css')).map(f => `public/art/${f}`)]) {
  test(`${file} has no nested rules`, () => expect(nested(readFileSync(file, 'utf8'))).toBeUndefined());
}
