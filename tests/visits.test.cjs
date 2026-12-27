const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('no counter or tracking without a configured tag', () => {
  let click;
  const window = { location: { pathname: '/plants.html' } };
  const document = {
    documentElement: { lang: 'en' },
    addEventListener: (_, fn) => { click = fn; },
    querySelectorAll: () => [], querySelector: () => null, getElementById: () => null
  };
  const code = fs.readFileSync('main.js','utf8');
  assert.doesNotMatch(code, /api\/visits|visit-count/);
  vm.runInNewContext(code, { document, window });
  const fire = link => click({ target: { closest: () => link } });
  fire({ protocol: 'mailto:' });
  const events = [];
  window.gtag = (_, name, params) => events.push([name, params]);
  fire({ protocol: 'tel:', dataset: {} });
  fire({ protocol: 'tel:', dataset: {trade: 'true'} });
  fire({ hostname: 'wa.me' });
  fire({ hostname: 'www.google.com', pathname: '/maps/search/' });
  fire({ protocol: 'mailto:' });
  assert.deepEqual(events.map(e => e[0]), ['click_call_retail','click_call_wholesale','click_whatsapp','click_directions','click_email']);
  for (const [, params] of events) assert.deepEqual({...params}, {page_path: '/plants.html', language: 'en'});
});
