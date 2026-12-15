/**
 * 小程序 Page({}) -> Vue Options API 兼容层
 *
 * 迁移价值：原小程序页面 JS 里的 this.setData() / 平级 methods / data 对象
 * 都不需要改写，由本层在运行时适配。这样 9 个页面的业务逻辑零改动即可复用，
 * 也避免「同一份逻辑在两端各维护一遍」。
 */
const LIFECYCLE_KEYS = new Set([
  'data', 'props', 'components', 'computed', 'watch', 'methods', 'setup',
  'beforeCreate', 'created', 'beforeMount', 'mounted', 'beforeUpdate', 'updated',
  'beforeUnmount', 'unmounted', 'onLoad', 'onShow', 'onHide', 'onUnload', 'onReady',
  'onPullDownRefresh', 'onReachBottom', 'onShareAppMessage', 'onShareTimeline',
  'onPageScroll', 'onResize', 'onTabItemTap', 'onBackPress',
  'onNavigationBarButtonTap', 'onNavigationBarSearchInputClicked',
]);

export function createPage(options) {
  const out = {};
  const methods = Object.assign({}, options.methods || {});

  Object.keys(options).forEach((k) => {
    if (k === 'methods') return;
    const v = options[k];
    // 只有 LIFECYCLE_KEYS 里列出的才是 uni 页面生命周期，必须留在页面选项上。
    // 千万不能用 /^on[A-Z]/ 一刀切：小程序里 onSearch / onSubject / onPeriod /
    // onKpTap / onOptionTap 这类「事件处理器」也是 on 开头，早期版本把它们误判成
    // 生命周期，导致搜索框、筛选 chip、周期切换、弹层选项全部点不动（模板 @click
    // 找不到方法，静默失效）。这里改成白名单判定，事件处理器一律注册为 methods。
    if (typeof v === 'function' && !LIFECYCLE_KEYS.has(k)) {
      methods[k] = v;                       // 平级函数 -> methods
    } else {
      out[k] = v;
    }
  });

  // 小程序的 data 是对象；Vue Options API 要求 data() 返回对象，深拷贝避免实例间共享
  if (out.data && typeof out.data === 'object') {
    const snapshot = JSON.parse(JSON.stringify(out.data));
    out.data = function () { return JSON.parse(JSON.stringify(snapshot)); };
  }

  // setData 兼容：直接赋值到 Vue 实例（data 中已声明的 key 保持响应式）
  methods.setData = function (obj) {
    const self = this;
    Object.keys(obj || {}).forEach((k) => {
      if (k.indexOf('.') === -1) {
        try { self[k] = obj[k]; } catch (e) { /* 只读属性忽略 */ }
      } else {
        // 支持 'a.b' 路径写法
        const parts = k.split('.');
        let t = self;
        for (let i = 0; i < parts.length - 1; i++) t = t[parts[i]];
        if (t) self.$set ? self.$set(t, parts[parts.length - 1], obj[k]) : (t[parts[parts.length - 1]] = obj[k]);
      }
    });
  };

  out.methods = methods;
  return out;
}

/** 事件 dataset 双端兼容：MP 走 dataset，H5 兜底 getAttribute('data-*') */
export function ds(e, key) {
  const ct = (e && e.currentTarget) || {};
  if (ct.dataset && ct.dataset[key] !== undefined) return ct.dataset[key];
  const tg = (e && e.target) || {};
  if (tg.dataset && tg.dataset[key] !== undefined) return tg.dataset[key];
  if (ct.getAttribute) {
    const v = ct.getAttribute('data-' + key);
    if (v !== null && v !== undefined) return v;
  }
  if (tg.getAttribute) {
    const v = tg.getAttribute('data-' + key);
    if (v !== null && v !== undefined) return v;
  }
  return undefined;
}

/** 页面跳转：非 tab 页统一用 navigateTo；tab 页用 reLaunch（本工程不用原生 tabBar） */
export function goTab(url) { uni.reLaunch({ url: url }); }
