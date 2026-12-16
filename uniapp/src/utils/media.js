/**
 * 媒体能力 —— 平台差异的两个集中点之一
 *
 *  MP-WEIXIN : <camera> 实时取景 + takePhoto + getFileSystemManager 读 base64
 *  H5        : 无实时取景，降级为 <input type="file" capture>（调系统相机/相册）
 *              + FileReader 读 base64
 *
 * 两端对上层暴露完全一致的签名，页面逻辑不需要写条件编译。
 */
import config from '@/config/index';

/** 是否有实时取景能力（决定 camera 页渲染哪套 UI） */
export function hasLiveCamera() {
  // #ifdef MP-WEIXIN
  return true;
  // #endif
  // #ifdef H5
  return false;
  // #endif
  return false;
}

/**
 * 返回 [{ path, name }]；MP 的 path 是临时文件路径，H5 的 path 是 File 对象
 * @param {number} count 最多可选张数
 * @param {'album'|'camera'} source 来源。album = 只开相册、绝不调起相机；
 *        camera = 只调相机（H5 用 capture 属性，MP 用 sourceType）。
 *        二者必须分开：H5 上只要带 capture 属性，安卓/微信会直接进相机，
 *        「相册导入」就名不副实。
 */
export function chooseImages(count, source) {
  count = count || 9;
  source = source === 'camera' ? 'camera' : 'album';
  return new Promise((resolve, reject) => {
    // #ifdef MP-WEIXIN
    uni.chooseMedia({
      count, mediaType: ['image'],
      sourceType: source === 'camera' ? ['camera'] : ['album'],
      sizeType: ['compressed'],
      success: (r) => resolve((r.tempFiles || []).map((f, i) => ({
        path: f.tempFilePath, name: 'paper_' + Date.now() + '_' + i + '.jpg',
      }))),
      fail: reject,
    });
    // #endif
    // #ifdef H5
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/*';
    input.multiple = count > 1;
    // 只有「拍照」才加 capture；相册入口绝不能带，否则手机上会直接拉起相机
    if (source === 'camera') {
      try { input.setAttribute('capture', config.H5_CAPTURE); } catch (e) { /* 桌面浏览器忽略 */ }
    }
    input.style.display = 'none';
    input.onchange = (e) => {
      const files = Array.from((e.target && e.target.files) || []);
      document.body.removeChild(input);
      if (!files.length) { reject(new Error('未选择图片')); return; }
      resolve(files.map((f) => ({ path: f, name: f.name || 'paper.jpg' })));
    };
    document.body.appendChild(input);
    input.click();
    // #endif
  });
}

/** 统一读成 base64（不含 data: 前缀） */
export function readAsBase64(path) {
  // #ifdef MP-WEIXIN
  return new Promise((resolve, reject) => {
    uni.getFileSystemManager().readFile({
      filePath: path, encoding: 'base64',
      success: (r) => resolve(r.data), fail: reject,
    });
  });
  // #endif
  // #ifdef H5
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result || '').split(',')[1] || '');
    fr.onerror = reject;
    fr.readAsDataURL(path);
  });
  // #endif
}

/** MP 实时取景快门；H5 降级为「只调相机」的 chooseImages(1, 'camera') */
export function takePhoto() {
  // #ifdef MP-WEIXIN
  return new Promise((resolve, reject) => {
    const ctx = uni.createCameraContext();
    ctx.takePhoto({
      quality: 'high',
      success: (r) => resolve([{ path: r.tempImagePath, name: 'photo_' + Date.now() + '.jpg' }]),
      fail: reject,
    });
  });
  // #endif
  // #ifdef H5
  return chooseImages(1, 'camera');
  // #endif
}

/** 相机权限检查：H5 由浏览器在调用时自行弹窗，无需预检 */
export function ensureCameraAuth() {
  // #ifdef MP-WEIXIN
  return new Promise((resolve) => {
    uni.getSetting({
      success: (r) => {
        if (r.authSetting['scope.camera'] === false) {
          uni.showModal({
            title: '需要相机权限',
            content: '拍摄试卷录入错题需要相机权限，请在设置中开启',
            confirmText: '去设置',
            success: (m) => { if (m.confirm) uni.openSetting(); },
            complete: () => resolve(true),
          });
        } else { resolve(true); }
      },
      fail: () => resolve(true),
    });
  });
  // #endif
  // #ifdef H5
  return Promise.resolve(true);
  // #endif
}
