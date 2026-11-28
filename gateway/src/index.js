'use strict';
/**
 * index.js — 网关入口（职责：有 express 依赖时加载真 Express 实现，离线缺依赖时打印一行说明并回落到零依赖 http 实现）
 */

/** 判断 express 是否可解析（离线环境通常不可，回退 server.js） */
function hasExpress() {
  try {
    require.resolve('express');
    return true;
  } catch (err) {
    return false;
  }
}

/** 启动网关：Express 4 优先，缺依赖回落零依赖运行器 */
function main() {
  if (hasExpress()) {
    console.log('[gateway] 检测到已安装 express，使用 src/express_app.js（真 Express 4 实现）');
    const app = require('./express_app');
    return app.start();
  }
  console.log(
    '[gateway] 未安装 express（离线环境，npm registry 不可达），回落到零依赖运行器 src/server.js；' +
      '真 Express 4 实现见 src/express_app.js（未实跑，待核查）'
  );
  return require('./server').start();
}

if (require.main === module) {
  main();
}

module.exports = { main, hasExpress };
