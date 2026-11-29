'use strict';
/**
 * index.js（test/） — 测试聚合入口（职责：让 Node 24 下 "node --test test/" 这种目录参数也能一次跑完全部用例文件）
 */

require('./routes.test.js');
require('./limits.test.js');
require('./proxy.test.js');
require('./config.test.js');
require('./metrics.test.js');
require('./static.test.js');
