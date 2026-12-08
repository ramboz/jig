// A passing check. It writes into the working directory to show the write lands in the scratch copy and not in the retained tree.
const fs = require('fs');
fs.writeFileSync('test-ran.txt', 'written by npm test\n');
console.log('TEST-OK event=' + process.env.npm_lifecycle_event + ' cwd=' + process.cwd());
