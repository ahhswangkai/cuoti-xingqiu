// 由 scripts/migrate.py 从原生小程序 utils 迁移生成
/**
 * 离线演示数据（USE_MOCK = true 时启用）。
 * 结构与服务端 /api/* 返回完全一致，切换到真实服务端无需改任何页面代码。
 */
const SUBJECTS = [
  { id: 1, code: 'math', name: '数学', color: '#8B6CFF' },
  { id: 2, code: 'physics', name: '物理', color: '#B6A2FF' },
  { id: 3, code: 'chemistry', name: '化学', color: '#00E5FF' },
  { id: 4, code: 'chinese', name: '语文', color: '#FF7A45' },
  { id: 5, code: 'english', name: '英语', color: '#FFC861' },
  { id: 6, code: 'biology', name: '生物', color: '#3DFFB0' },
  { id: 7, code: 'history', name: '历史', color: '#FFC861' },
  { id: 8, code: 'geography', name: '地理', color: '#00E5FF' },
  { id: 9, code: 'politics', name: '政治', color: '#FF3D9A' },
];

const KPS = [
  { id: 3, name: '图像与性质', path: '数学/函数与导数/二次函数/图像与性质', subject_id: 1 },
  { id: 6, name: '一元二次不等式', path: '数学/函数与导数/一元二次不等式', subject_id: 1 },
  { id: 13, name: '牛顿第二定律应用', path: '物理/力学/牛顿运动定律/牛顿第二定律应用', subject_id: 2 },
  { id: 20, name: '方程式配平', path: '化学/化学反应/氧化还原反应/方程式配平', subject_id: 3 },
  { id: 25, name: '完形填空·上下文逻辑', path: '英语/完形填空·上下文逻辑', subject_id: 5 },
];

const MISTAKES = [
  { id: 1, paper_id: 1, q_no: '12', stem: '已知二次函数 y = x² − 2x − 3，求其图像与 x 轴的交点坐标及顶点坐标。',
    my_answer: '(−1,0),(3,0)；顶点 (1,−3)', right_answer: '(−1,0),(3,0)；顶点 (1,−4)',
    subject_id: 1, kp_ids: [3], cause: '计算失误', sub_cause: '过程思路正确，结果数值有误',
    question_type: '解答', difficulty: 3, mastery: '未掌握', error_count: 3,
    note: '求顶点必须先配方，不能直接用常数项', created_at: '2026-12-05', updated_at: '2026-12-07',
    next_review: '2026-12-08', review_stage: 1 },
  { id: 2, paper_id: 1, q_no: '8', stem: '质量为 2kg 的物体在水平面上受 6N 水平拉力，动摩擦因数 0.2，求物体加速度。',
    my_answer: '3 m/s²', right_answer: '1 m/s²', subject_id: 2, kp_ids: [13],
    cause: '概念不清', sub_cause: '忘记减去摩擦力', question_type: '解答', difficulty: 3,
    mastery: '巩固中', error_count: 3, note: '', created_at: '2026-12-04', updated_at: '2026-12-07',
    next_review: '2026-12-07', review_stage: 2 },
  { id: 3, paper_id: 1, q_no: '14', stem: '配平 KMnO₄ + HCl → KCl + MnCl₂ + Cl₂↑ + H₂O，求 Cl₂ 的化学计量数。',
    my_answer: '2', right_answer: '5', subject_id: 3, kp_ids: [20], cause: '审题偏差',
    sub_cause: '看错设问对象', question_type: '填空', difficulty: 4, mastery: '未掌握',
    error_count: 2, note: '', created_at: '2026-12-03', updated_at: '2026-12-06',
    next_review: '2026-12-06', review_stage: 1 },
  { id: 4, paper_id: 1, q_no: '15', stem: '若不等式 x² − (a+1)x + a < 0 的解集为 (1,3)，求实数 a 的值。',
    my_answer: '空题未作答', right_answer: 'a = 3', subject_id: 1, kp_ids: [6], cause: '思路卡壳',
    sub_cause: '空题/未作答', question_type: '填空', difficulty: 4, mastery: '未掌握',
    error_count: 2, note: '', created_at: '2026-12-04', updated_at: '2026-12-06',
    next_review: '2026-12-07', review_stage: 1 },
  { id: 5, paper_id: 1, q_no: '完形', stem: "The scientist's findings, though initially ___, were later confirmed by further experiments.",
    my_answer: 'B', right_answer: 'A', subject_id: 5, kp_ids: [25], cause: '知识遗忘',
    sub_cause: '上下文逻辑转折判断遗忘', question_type: '选择', difficulty: 3, mastery: '已掌握',
    error_count: 1, note: '', created_at: '2026-11-28', updated_at: '2026-12-01',
    next_review: null, review_stage: 5 },
];

const RECOGNIZE_CARDS = [
  { ocr_id: 101, q_no: '12', stem: '已知二次函数 y = x² − 2x − 3，求其图像与 x 轴的交点坐标及顶点坐标。',
    my_answer: '(−1,0),(3,0)；顶点 (1,−3)', right_answer: '(−1,0),(3,0)；顶点 (1,−4)',
    image_url: '', ocr_confidence: 0.96, handwriting_filtered: true, confidence: 0.96,
    needs_review: false, default_selected: true, level: 'high',
    tags: { subject_id: 1, subject_name: '数学', kp_ids: [3], kp_paths: [KPS[0]],
            cause: '计算失误', question_type: '解答', difficulty: 3, sub_cause: '配方错误' } },
  { ocr_id: 102, q_no: '15', stem: '若不等式 x² − (a+1)x + a < 0 的解集为 (1, 3)，求实数 a 的值。',
    my_answer: '', right_answer: 'a = 3', image_url: '', ocr_confidence: 0.93,
    handwriting_filtered: true, confidence: 0.93, needs_review: false, default_selected: true, level: 'high',
    tags: { subject_id: 1, subject_name: '数学', kp_ids: [6], kp_paths: [KPS[1]],
            cause: '思路卡壳', question_type: '填空', difficulty: 4, sub_cause: '空题/未作答' } },
  { ocr_id: 103, q_no: '17', stem: '如图，直线与抛物线交于 A、B 两点，求弦长 |AB|。（图形未完整识别）',
    my_answer: '', right_answer: '', image_url: '', ocr_confidence: 0.71,
    handwriting_filtered: true, confidence: 0.71, needs_review: true, default_selected: false, level: 'low',
    tags: { subject_id: 1, subject_name: '数学', kp_ids: [9, 10], kp_paths: [],
            cause: '思路卡壳', question_type: '解答', difficulty: 4, sub_cause: '缺正确答案，需人工补充' } },
];

/** 离线演示也保留「圈选一次录入多道题」的交互：按合并组数生成对应卡片 */
let MOCK_SELECTIONS = [];
let MOCK_CROP_ONLY = false;
let MOCK_SETTINGS = {};

function mockSelectionGroups() {
  const seen = {};
  let n = 0;
  MOCK_SELECTIONS.forEach(function (s) {
    const g = Number((s && s.group) || 0);
    if (g > 0) {
      if (!seen[g]) { seen[g] = 1; n += 1; }
    } else { n += 1; }
  });
  return n;
}

const PRACTICE_QUESTIONS = [
  { no: 1, question_id: 201, stem: '抛物线 y = 2x² − 8x + 5 的对称轴方程为 ______。',
    options: [], question_type: '填空', difficulty: 2, kp_ids: [3], source: '同步题库' },
  { no: 2, question_id: 202, stem: '若二次函数 y = x² − 4x + m 的图像顶点在直线 y = −2 上，则 m 的值为（　）',
    options: ['A. m = 6', 'B. m = 2', 'C. m = −2', 'D. m = 4'],
    question_type: '选择', difficulty: 3, kp_ids: [3], source: 'AI变式题' },
  { no: 3, question_id: 203, stem: '若不等式 x² + mx + 1 ≥ 0 对一切实数 x 恒成立，则 m 的取值范围是（　）',
    options: ['A. [−2,2]', 'B. (−∞,−2]∪[2,+∞)', 'C. R', 'D. ∅'],
    question_type: '选择', difficulty: 3, kp_ids: [6], source: '高考真题' },
];
const PRACTICE_ANSWERS = { 201: 'x = 2', 202: 'B', 203: 'A' };
const PRACTICE_ANALYSIS = {
  201: '对称轴 x = −b/2a = 8/4 = 2。',
  202: '配方 y = (x−2)² + m − 4，顶点纵坐标 m−4 = −2，故 m = 2，选 B。',
  203: '判别式 Δ = m² − 4 ≤ 0，得 −2 ≤ m ≤ 2，选 A。',
};

function clone(v) { return JSON.parse(JSON.stringify(v)); }

function parseQuery(path) {
  const q = {};
  const i = path.indexOf('?');
  if (i < 0) return q;
  path.slice(i + 1).split('&').forEach(function (kv) {
    const p = kv.split('=');
    if (p[0]) q[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || '');
  });
  return q;
}

function handle(path, method, data) {
  const raw = String(path || '');
  const p = raw.split('?')[0].replace(/^\/api/, '');
  const q = parseQuery(raw);
  let res = {};

  if (p === '/health') {
    res = { status: 'running', db: 'mock', counts: { subjects: 9, knowledge_points: 30, questions: 30, mistakes: 12 } };
  } else if (p === '/wx/login') {
    res = { openid: 'demo_openid_001', token: 'mock_token', user_id: 1, is_new: false };
  } else if (p === '/upload/image') {
    res = { url: 'cos://demo/' + (data && data.name || 'paper.jpg'), name: (data && data.name) || 'paper.jpg' };
  } else if (p === '/subjects') {
    res = SUBJECTS;
  } else if (p === '/knowledge-points') {
    res = KPS.filter(function (k) { return !q.subject_id || k.subject_id === Number(q.subject_id); });
  } else if (p === '/me') {
    res = { id: 1, nickname: '毛豆', grade: '高二', textbook_version: '人教版',
            daily_quota: 10, quota_used: 4, remind_at: '19:30', intervals: [1, 3, 7, 15, 30],
            stats: { total_mistakes: 128, week_practiced: 46, mastered: 29 } };
  } else if (p === '/home') {
    res = {
      today: { date: '2026-12-07', pending_count: 12, total_planned: 12, completed_today: 4,
               completion_rate: 0.33, tasks: MISTAKES.slice(0, 3).map(function (m, i) {
                 return { plan_id: i + 1, mistake_id: m.id, stem: m.stem, subject_id: m.subject_id,
                          kp_ids: m.kp_ids, cause: m.cause, mastery: m.mastery, difficulty: m.difficulty,
                          error_count: m.error_count, question_type: m.question_type,
                          due_date: m.next_review || '2026-12-07', stage: m.review_stage,
                          overdue_days: i === 0 ? 1 : 0, priority: i === 0 ? '已逾期' : '今日待复习' };
               }) },
      weak_knowledge_points: [
        { kp_id: 3, name: '二次函数图像与性质', count: 8, error_rate: 0.82 },
        { kp_id: 13, name: '牛顿第二定律应用', count: 6, error_rate: 0.64 },
        { kp_id: 20, name: '氧化还原方程式配平', count: 5, error_rate: 0.51 },
      ],
      recent_mistakes: MISTAKES.slice(0, 3),
      week_summary: { total_mistakes: 128, mastered: 29, mastery_rate: 0.23,
                      practiced: 46, accuracy: 0.78, pending_review: 12 },
    };
  } else if (p === '/papers/upload') {
    MOCK_SELECTIONS = ((data && data.selections) || []).slice();
    MOCK_CROP_ONLY = !!(data && data.crop_only);
    res = { paper_id: 2, status: 'uploaded', next: '/papers/2/recognize' };
  } else if (/^\/papers\/\d+\/recognize$/.test(p)) {
    const n = mockSelectionGroups();
    if (n) {
      const cards = [];
      for (let i = 0; i < n; i += 1) {
        const base = clone(RECOGNIZE_CARDS[i % RECOGNIZE_CARDS.length]);
        base.ocr_id = 200 + i;
        base.q_no = String(i + 1);
        base.stem = '【裁剪第 ' + (i + 1) + ' 题】' + base.stem;
        base.default_selected = true;
        base.needs_review = false;
        base.selection = true;
        base.image_scope = MOCK_CROP_ONLY ? 'crop_only' : 'selection';
        base.image_url = MOCK_CROP_ONLY ? 'local://crop_' + (i + 1) : base.image_url;
        cards.push(base);
      }
      res = { paper_id: 2, paper_name: '裁剪试卷', elapsed: '1.8s', count: cards.length,
              paper_image_url: '', paper_image_urls: [],
              selection_mode: true, selection_count: n,
              selection_box_count: MOCK_SELECTIONS.length, crop_only: MOCK_CROP_ONLY,
              cards: cards };
    } else {
      res = { paper_id: 2, paper_name: '12月月考_数学_第2页', elapsed: '2.4s',
              count: RECOGNIZE_CARDS.length, cards: clone(RECOGNIZE_CARDS) };
    }
  } else if (/^\/ocr-questions\/\d+$/.test(p)) {
    res = { ocr_id: 103, reclassified: { cause: '思路卡壳', kp_ids: [10], confidence: 0.82 } };
  } else if (p === '/mistakes/confirm') {
    const items = (data && data.items) || [];
    res = { created: [{ mistake_id: 13, q_no: '17', plan_id: 11 }],
            merged: [{ mistake_id: 1, q_no: '12', similarity: 0.8935, action: '合并到已有错题' },
                     { mistake_id: 4, q_no: '15', similarity: 0.9636, action: '合并到已有错题' }],
            skipped: items.filter(function (i) { return !i.selected; }).map(function (i) { return { ocr_id: i.ocr_id }; }),
            summary: { new: 1, deduplicated: 2, skipped: 0 } };
  } else if (p === '/mistakes') {
    let list = clone(MISTAKES);
    if (q.mastery) list = list.filter(function (m) { return m.mastery === q.mastery; });
    if (q.subject_id) list = list.filter(function (m) { return m.subject_id === Number(q.subject_id); });
    if (q.cause) list = list.filter(function (m) { return m.cause === q.cause; });
    if (q.kp_id) list = list.filter(function (m) { return (m.kp_ids || []).indexOf(Number(q.kp_id)) >= 0; });
    if (q.paper_id) list = list.filter(function (m) { return Number(m.paper_id || 1) === Number(q.paper_id); });
    if (q.due_today) list = list.filter(function (m) { return !!m.next_review; });
    if (q.keyword) list = list.filter(function (m) { return m.stem.indexOf(q.keyword) >= 0; });
    res = { total: list.length,
            counts: { '未掌握': 3, '巩固中': 1, '已掌握': 1 },
            filters: q, items: list };
  } else if (/^\/mistakes\/\d+\/tags$/.test(p)) {
    res = { mistake_id: Number(p.split('/')[2]), updated_fields: Object.keys(data || {}) };
  } else if (/^\/mistakes\/\d+$/.test(p)) {
    const id = Number(p.split('/')[2]);
    const m = clone(MISTAKES.find(function (x) { return x.id === id; }) || MISTAKES[0]);
    m.kp_paths = m.kp_ids.map(function (k) { return KPS.find(function (x) { return x.id === k; }); }).filter(Boolean);
    m.subject_name = SUBJECTS[m.subject_id - 1].name;
    m.timeline = [
      { event: '复习仍出错', detail: '第 2 次复习未通过，掌握度维持「未掌握」', created_at: '2026-12-06' },
      { event: '复习仍出错', detail: '第 1 次复习未通过', created_at: '2026-12-05' },
      { event: '录入错题', detail: '来源：12月月考 第12题 · 错因：计算失误', created_at: '2026-12-05' },
    ];
    m.review_plan = [{ id: 1, stage: 1, due_date: '2026-12-08', status: 'pending', consecutive_correct: 0 }];
    m.analysis = {
      source: '题库解析 + 错因提示', reference_similarity: 0.89,
      steps: [
        { step: 1, text: '配方：y = (x − 1)² − 4，故顶点为 (1, −4)。你算成 −3，是把常数项 −3 直接当成了顶点纵坐标。' },
        { step: 2, text: '令 y = 0，解 x² − 2x − 3 = 0 得 x = −1 或 x = 3，交点为 (−1,0)、(3,0)。' },
        { step: 3, text: '正确答案：(−1,0),(3,0)；顶点 (1,−4)。你的答案：(−1,0),(3,0)；顶点 (1,−3)。' },
        { step: 4, text: '易错提醒：本题错因归类为「计算失误」，复习时重点检查配方步骤，不要只背答案。' },
      ],
    };
    m.similar_questions = 5;
    res = m;
  } else if (p === '/review/today') {
    res = { date: '2026-12-07', pending_count: 3, total_planned: 12, completed_today: 4,
            completion_rate: 0.33,
            tasks: MISTAKES.slice(0, 3).map(function (m, i) {
              return { plan_id: i + 1, mistake_id: m.id, stem: m.stem, subject_id: m.subject_id,
                       kp_ids: m.kp_ids, cause: m.cause, mastery: m.mastery, difficulty: m.difficulty,
                       error_count: m.error_count, question_type: m.question_type,
                       due_date: i === 0 ? '2026-12-06' : '2026-12-07', stage: 1,
                       overdue_days: i === 0 ? 1 : 0, priority: i === 0 ? '已逾期' : '今日待复习' };
            }) };
  } else if (p === '/review/submit') {
    res = { mistake_id: (data && data.mistake_id) || 1, mastery: '未掌握', stage: 2,
            consecutive_correct: 1, due_date: '2026-12-10', plan_status: 'pending',
            error_count: 3, detail: '第 3 次复习答对，下次复习 2026-12-10' };
  } else if (p === '/practice/generate') {
    res = { practice_id: 1, title: '举一反三练习', size: PRACTICE_QUESTIONS.length,
            estimated_minutes: 6, target_kp_ids: [3], avg_difficulty: 3.0,
            questions: clone(PRACTICE_QUESTIONS) };
  } else if (/^\/practice\/\d+$/.test(p)) {
    res = { practice_id: 1, title: '举一反三练习', source: '错题知识点：3',
            questions: clone(PRACTICE_QUESTIONS) };
  } else if (p === '/practice/submit') {
    const qid = Number((data && data.question_id) || 201);
    const answer = String((data && data.answer) || '').trim().toUpperCase();
    const right = String(PRACTICE_ANSWERS[qid] || '').toUpperCase();
    const correct = answer === right || (answer && right.indexOf(answer) >= 0 && answer.length > 1);
    res = { question_id: qid, correct: !!correct, mode: 'auto',
            answer: PRACTICE_ANSWERS[qid] || '', analysis: PRACTICE_ANALYSIS[qid] || '',
            mastery_change: { mistake_id: (data && data.mistake_id) || 1, mastery: '未掌握',
                              stage: 2, due_date: '2026-12-10', detail: '掌握度已更新' } };
  } else if (p === '/questions') {
    res = PRACTICE_QUESTIONS.map(function (q) {
      return { id: q.question_id, stem: q.stem, options: q.options, answer: PRACTICE_ANSWERS[q.question_id],
               analysis: PRACTICE_ANALYSIS[q.question_id], question_type: q.question_type,
               difficulty: q.difficulty, kp_ids: q.kp_ids, source: q.source, correct_rate: 0.6 };
    });
  } else if (p === '/filter-options') {
    // 与服务端 /api/filter-options 同构：离线预览时也从演示错题聚合，选项不写死
    const subCnt = {}, kpCnt = {}, causeCnt = {}, masteryCnt = {};
    MISTAKES.forEach(function (m) {
      subCnt[m.subject_id] = (subCnt[m.subject_id] || 0) + 1;
      (m.kp_ids || []).forEach(function (k) { kpCnt[k] = (kpCnt[k] || 0) + 1; });
      causeCnt[m.cause] = (causeCnt[m.cause] || 0) + 1;
      masteryCnt[m.mastery] = (masteryCnt[m.mastery] || 0) + 1;
    });
    res = {
      subjects: [{ id: 0, name: '全部学科', count: MISTAKES.length }].concat(
        Object.keys(subCnt).map(function (k) {
          const s = SUBJECTS.find(function (x) { return x.id === Number(k); });
          return { id: Number(k), name: s ? s.name : k, count: subCnt[k] };
        })),
      knowledge_points: Object.keys(kpCnt).map(function (k) {
        const x = KPS.find(function (y) { return y.id === Number(k); });
        return { id: Number(k), name: x ? x.path.split('/').slice(-2).join('·') : k,
                 count: kpCnt[k], subject_id: x ? x.subject_id : 0 };
      }),
      causes: Object.keys(causeCnt).map(function (k) { return { name: k, count: causeCnt[k] }; }),
      mastery: Object.keys(masteryCnt).map(function (k) { return { name: k, count: masteryCnt[k] }; }),
    };
  } else if (p === '/knowledge-progress') {
    const agg = {};
    MISTAKES.forEach(function (m) {
      (m.kp_ids || []).forEach(function (k) {
        const a = agg[k] || (agg[k] = { count: 0, score: 0 });
        a.count += 1;
        a.score += m.mastery === '已掌握' ? 1 : m.mastery === '巩固中' ? 0.65 : 0.3;
      });
    });
    res = { total: Object.keys(agg).length, items: Object.keys(agg).map(function (k) {
      const x = KPS.find(function (y) { return y.id === Number(k); });
      return { kp_id: Number(k), name: x ? x.path.split('/').slice(-2).join('·') : k,
               subject: x ? (SUBJECTS.find(function (s) { return s.id === x.subject_id; }) || {}).name : '',
               count: agg[k].count, pct: Math.round(agg[k].score / agg[k].count * 100),
               error_rate: 0.5 };
    }) };
  } else if (p === '/recognize/status') {
    res = { step: 5, total: 5, stage: '识别完成', elapsed: 6, done: true, failed: false };
  } else if (p === '/report') {
    const period = q.period || 'week';
    res = {
      period: period,
      period_label: period === 'month' ? '本月' : period === 'term' ? '本学期' : '本周',
      since: '2026-12-01', bucket_unit: period === 'week' ? '天' : period === 'month' ? '周' : '月',
      summary: { total_mistakes: 128, mastered: 29, mastery_rate: 0.23,
                 practiced: 46, accuracy: 0.78, pending_review: 12 },
      radar: [
        { subject_id: 1, subject: '数学', score: 62, mistakes: 48 },
        { subject_id: 2, subject: '物理', score: 71, mistakes: 32 },
        { subject_id: 3, subject: '化学', score: 58, mistakes: 28 },
        { subject_id: 4, subject: '语文', score: 74, mistakes: 8 },
        { subject_id: 5, subject: '英语', score: 86, mistakes: 12 },
      ],
      cause_distribution: [
        { cause: '概念不清', count: 44 }, { cause: '计算失误', count: 33 },
        { cause: '思路卡壳', count: 24 }, { cause: '审题偏差', count: 15 },
        { cause: '知识遗忘', count: 12 },
      ],
      accuracy_trend: [
        { week: '第1周', label: '第1周', accuracy: 0.60, count: 8 },
        { week: '第2周', label: '第2周', accuracy: 0.65, count: 8 },
        { week: '第3周', label: '第3周', accuracy: 0.68, count: 8 },
        { week: '第4周', label: '第4周', accuracy: 0.72, count: 8 },
        { week: '第5周', label: '第5周', accuracy: 0.75, count: 8 },
        { week: '本周', label: '本周', accuracy: 0.78, count: 6 },
      ],
      weak_ranking: [
        { rank: 1, subject_id: 3, subject: '化学', score: 58, mistakes: 28, top_kp_ids: [20] },
        { rank: 2, subject_id: 1, subject: '数学', score: 62, mistakes: 48, top_kp_ids: [3] },
        { rank: 3, subject_id: 2, subject: '物理', score: 71, mistakes: 32, top_kp_ids: [13] },
      ],
      advice: '本周「概念不清」类错题占比最高（44 题），且集中在化学。建议每天安排 5 分钟限时专项训练，并在录入时准确勾选错因标签，以便系统生成针对性练习。',
    };
  } else if (p === '/export/paper') {
    // 与服务端 export_paper 一致：传 mistake_ids 时只导出勾选的题目，不传则全部
    const ids = ((data && data.mistake_ids) || []).map(Number);
    let pool = clone(MISTAKES);
    if (ids.length) pool = pool.filter(function (m) { return ids.indexOf(m.id) >= 0; });
    const withAns = !!(data && data.include_answer);
    res = { title: (data && data.title) || '错题重做卷', generated_at: '2026-12-07',
            count: pool.length, include_answer: withAns,
            items: pool.map(function (m, i) {
              const it = { no: i + 1, mistake_id: m.id, stem: m.stem,
                           question_type: m.question_type, difficulty: m.difficulty,
                           kp_ids: m.kp_ids, cause: m.cause,
                           image_url: m.image_url || '', paper_image_url: m.paper_image_url || '',
                           paper_image_urls: m.paper_image_urls || [],
                           answer_space: m.question_type === '解答' ? 3 : 1 };
              if (withAns) { it.right_answer = m.right_answer; it.my_answer = m.my_answer; }
              return it;
            }) };
  } else if (p === '/papers' && method === 'GET') {
    res = [{ id: 1, name: '12月月考_数学', label: '12月月考_数学', exam_date: '2026-12-07', count: 5 }];
  } else if (p === '/questions/favorites') {
    res = [];
  } else if (/^\/questions\/\d+\/favorite$/.test(p)) {
    res = { question_id: Number(p.split('/')[2]), favorited: !(data && data.cancel) };
  } else if (/^\/questions\/\d+\/hint$/.test(p)) {
    res = { question_id: Number(p.split('/')[2]), kp_paths: [],
            hint: '先把已知条件列出来，回忆对应知识点的定义与常用公式，再逐步代入推导。' };
  } else if (/^\/questions\/\d+\/to-mistake$/.test(p)) {
    res = { mistake_id: 900 + Number(p.split('/')[2]), created: true };
  } else if (p === '/me/settings' && method === 'GET') {
    res = clone(MOCK_SETTINGS);
  } else if (p === '/me/settings') {
    MOCK_SETTINGS[(data && data.key) || 'common'] = (data && data.value) || '';
    res = clone(MOCK_SETTINGS);
  } else {
    res = { hint: 'mock 未覆盖该接口', path: p };
  }

  return new Promise(function (resolve) {
    setTimeout(function () { resolve(res); }, 120);
  });
}

export default { handle: handle, SUBJECTS: SUBJECTS, KPS: KPS };
