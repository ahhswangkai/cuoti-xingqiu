/**
 * 裁剪工具 —— 把用户在预览图上框出的区域，裁成**真实的图片文件**。
 *
 * 关键约定：bbox 是相对原图宽/高归一化到 0~1000 的 [x1,y1,x2,y2]，
 * 与预览时的 aspectFit 缩放无关，所以裁剪直接用原图像素计算。
 *
 *  H5        : Image(blobURL) + Canvas.toBlob → File（可直接走 base64 上传）
 *  MP-WEIXIN : 页面隐藏 canvas + createCanvasContext + canvasToTempFilePath
 *
 * 上层只拿 [{ path, name, width, height }]，与 chooseImages() 的返回签名一致，
 * 因此 api.uploadImage() 不用改。
 */
function norm(n) {
  return {
    x1: Math.max(0, Math.min(1000, Number(n.x1) || 0)),
    y1: Math.max(0, Math.min(1000, Number(n.y1) || 0)),
    x2: Math.max(0, Math.min(1000, Number(n.x2) || 0)),
    y2: Math.max(0, Math.min(1000, Number(n.y2) || 0)),
  };
}

/** 归一化框 → 原图像素矩形，留出最少 8px 防止裁出 0 宽图 */
function pixelRect(box, W, H) {
  const b = norm(box);
  const x = Math.max(0, Math.floor(Math.min(b.x1, b.x2) / 1000 * W));
  const y = Math.max(0, Math.floor(Math.min(b.y1, b.y2) / 1000 * H));
  const x2 = Math.min(W, Math.ceil(Math.max(b.x1, b.x2) / 1000 * W));
  const y2 = Math.min(H, Math.ceil(Math.max(b.y1, b.y2) / 1000 * H));
  return { x: x, y: y, w: Math.max(8, x2 - x), h: Math.max(8, y2 - y) };
}

function fname() {
  return 'crop_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8) + '.jpg';
}

function cropH5(page, box) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = function () {
      try {
        const W = img.naturalWidth || img.width;
        const H = img.naturalHeight || img.height;
        const r = pixelRect(box, W, H);
        const canvas = document.createElement('canvas');
        canvas.width = r.w;
        canvas.height = r.h;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = '#EAF4FF';
        ctx.fillRect(0, 0, r.w, r.h);
        ctx.drawImage(img, r.x, r.y, r.w, r.h, 0, 0, r.w, r.h);
        canvas.toBlob(function (blob) {
          if (!blob) { reject(new Error('裁剪失败')); return; }
          const name = fname();
          let path;
          try {
            path = new File([blob], name, { type: 'image/jpeg' });
          } catch (e) {
            // 老浏览器没有 File 构造器：Blob 同样能被 FileReader 读成 base64
            path = blob;
            path.name = name;
          }
          resolve({ path: path, name: name, width: r.w, height: r.h });
        }, 'image/jpeg', 0.92);
      } catch (e) { reject(e); }
    };
    img.onerror = function () { reject(new Error('原图加载失败，无法裁剪')); };
    img.src = page.preview || page.path;
  });
}

function cropMp(page, box, vm) {
  return new Promise((resolve, reject) => {
    uni.getImageInfo({
      src: page.path,
      success: function (info) {
        const r = pixelRect(box, info.width, info.height);
        // canvas 尺寸是响应式的，先更新再等一帧，否则 canvasToTempFilePath 会截到旧尺寸
        if (vm) vm.cropSize = { w: r.w, h: r.h };
        setTimeout(function () {
          try {
            const ctx = uni.createCanvasContext('cropCanvas', vm);
            ctx.drawImage(page.path, r.x, r.y, r.w, r.h, 0, 0, r.w, r.h);
            ctx.draw(false, function () {
              uni.canvasToTempFilePath({
                canvasId: 'cropCanvas',
                x: 0, y: 0, width: r.w, height: r.h,
                destWidth: r.w, destHeight: r.h,
                fileType: 'jpg', quality: 0.92,
                success: function (res) {
                  resolve({ path: res.tempFilePath, name: fname(), width: r.w, height: r.h });
                },
                fail: reject,
              }, vm);
            });
          } catch (e) { reject(e); }
        }, 40);
      },
      fail: reject,
    });
  });
}

/** 裁一张；page 来自 pending 队列，box 为 normBox 结果 */
export function cropOne(page, box, vm) {
  // #ifdef H5
  return cropH5(page, box);
  // #endif
  // #ifdef MP-WEIXIN
  return cropMp(page, box, vm);
  // #endif
  return Promise.reject(new Error('当前平台不支持裁剪'));
}

/**
 * 把整个待识别队列的所有框裁成图片列表。
 * 输出按「页序 → 框序」排列，正好对应后续 image_urls 的数组顺序；
 * group 原样带出，服务端据此把多个裁剪块合并成一道题。
 */
export function cropAll(pages, vm, limit) {
  const jobs = [];
  (pages || []).forEach(function (p, i) {
    (p.boxes || []).forEach(function (b) {
      if (limit && jobs.length >= limit) return;
      jobs.push(cropOne(p, b, vm).then(function (c) {
        return Object.assign({}, c, {
          page_index: i + 1,
          group: b.group || 0,
          bbox: [b.x1, b.y1, b.x2, b.y2],
        });
      }));
    });
  });
  return Promise.all(jobs);
}

export default { cropOne, cropAll };
