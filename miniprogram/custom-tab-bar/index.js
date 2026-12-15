Component({
  data: {
    selected: 0,
    list: [
      { path: '/pages/index/index', text: '首页', iconOff: 'ic-home', iconOn: 'ic-home-on' },
      { path: '/pages/mistakes/mistakes', text: '错题本', iconOff: 'ic-book', iconOn: 'ic-book-on' },
      { path: '/pages/practice/practice', text: '练习', iconOff: 'ic-dumbbell', iconOn: 'ic-dumbbell-on' },
      { path: '/pages/mine/mine', text: '我的', iconOff: 'ic-user', iconOn: 'ic-user-on' },
    ],
  },
  methods: {
    onTap: function (e) {
      const path = e.currentTarget.dataset.path;
      const idx = Number(e.currentTarget.dataset.idx);
      if (idx === this.data.selected) return;
      wx.switchTab({ url: path });
    },
    goCamera: function () {
      // camera 为沉浸式二级页，用 navigateTo，不显示 TabBar
      wx.navigateTo({ url: '/pages/camera/camera' });
    },
  },
});
