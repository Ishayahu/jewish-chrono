const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: './specs',
  workers: 1,
  use: { baseURL: 'http://127.0.0.1:8765', viewport: {width:1440,height:900}, locale:'ru-RU', timezoneId:'UTC', colorScheme:'light', deviceScaleFactor:1 },
  projects: [{name:'chromium',use:{browserName:'chromium'}},{name:'firefox',use:{browserName:'firefox'}},{name:'webkit',use:{browserName:'webkit'}}],
  webServer: {command:'python3 -m http.server 8765 --bind 127.0.0.1 --directory ../..',url:'http://127.0.0.1:8765',reuseExistingServer:false},
  reporter: [['list'],['html',{open:'never'}]]
});
