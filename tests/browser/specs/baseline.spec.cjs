const { test, expect } = require('@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const fixture = fs.readFileSync(path.join(__dirname,'../../fixtures/christianity/graph.jsonld'),'utf8');
for (const [pagePath, selector, name] of [['/christianity/','#graph','graph'],['/christianity/matrix.html','#matrix','matrix']]) {
  test(name + ' renders frozen dataset', async ({page}) => {
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/christianity/data/graph.jsonld*', route => route.fulfill({contentType:'application/ld+json',body:fixture}));
    await page.goto(pagePath);
    const content = page.locator(selector);
    await expect(content).not.toHaveText('Загрузка…');
    await expect(content.locator(name === 'graph' ? 'ul.tree' : 'table').first()).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    expect(errors).toEqual([]);
    await expect(page).toHaveScreenshot(name+'.png',{animations:'disabled',fullPage:true});
  });
}
