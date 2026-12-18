"""SQLite 数据层：建表 + 演示种子数据。

生产环境迁移说明见 README：PostgreSQL + pgvector 替换这里的向量检索，
其余表结构可原样保留。
"""
import sqlite3
import json
import os
import random
import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "..", "data", "mistakes.db")


def jdump(v):
    return json.dumps(v, ensure_ascii=False)


def jload(v, default=None):
    if not v:
        return default if default is not None else []
    try:
        return json.loads(v)
    except (ValueError, TypeError):
        return default if default is not None else []


def today():
    return datetime.date.today()


def dstr(d):
    return d.isoformat() if hasattr(d, "isoformat") else str(d)


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    # timeout 是 SQLite 写锁等待上限：真实 AI 识别可能耗时较久，
    # 给并发写请求留出排队时间，避免直接抛 database is locked。
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA busy_timeout = 30000")
    return c


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, openid TEXT UNIQUE, nickname TEXT, grade TEXT,
  textbook_version TEXT, daily_quota INTEGER DEFAULT 10, quota_used INTEGER DEFAULT 0,
  remind_at TEXT DEFAULT '19:30', intervals TEXT,
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS subjects (
  id INTEGER PRIMARY KEY, code TEXT UNIQUE, name TEXT, color TEXT, enabled INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS knowledge_points (
  id INTEGER PRIMARY KEY, subject_id INTEGER, parent_id INTEGER, name TEXT,
  level INTEGER, path TEXT, textbook_version TEXT, difficulty_base REAL DEFAULT 3.0,
  related_ids TEXT DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY, subject_id INTEGER, kp_ids TEXT, question_type TEXT,
  stem TEXT, options TEXT DEFAULT '[]', answer TEXT, analysis TEXT,
  difficulty INTEGER DEFAULT 3, source TEXT, tags TEXT DEFAULT '[]',
  correct_rate REAL DEFAULT 0.6, created_at TEXT DEFAULT (datetime('now','localtime')),
  grading_policy TEXT DEFAULT '', key_points TEXT DEFAULT '[]', material TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS papers (
  id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, exam_type TEXT, exam_date TEXT,
  image_urls TEXT DEFAULT '[]', status TEXT DEFAULT 'uploaded',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS ocr_questions (
  id INTEGER PRIMARY KEY, paper_id INTEGER, q_no TEXT, stem TEXT,
  my_answer TEXT, right_answer TEXT, image_url TEXT,
  paper_image_url TEXT DEFAULT '', paper_image_urls TEXT DEFAULT '',
  has_figure INTEGER DEFAULT 0, cross_page INTEGER DEFAULT 0,
  bbox TEXT DEFAULT '', image_scope TEXT DEFAULT '', image_regions TEXT DEFAULT '',
  ocr_confidence REAL, status TEXT DEFAULT 'pending',
  grading_policy TEXT DEFAULT '', key_points TEXT DEFAULT '[]', material TEXT DEFAULT '',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS mistakes (
  id INTEGER PRIMARY KEY, user_id INTEGER, paper_id INTEGER, q_no TEXT,
  question_id INTEGER, stem TEXT, my_answer TEXT, right_answer TEXT,
  subject_id INTEGER, kp_ids TEXT DEFAULT '[]', cause TEXT, sub_cause TEXT,
  question_type TEXT, difficulty INTEGER DEFAULT 3,
  mastery TEXT DEFAULT '未掌握', error_count INTEGER DEFAULT 1,
  note TEXT DEFAULT '', fingerprint TEXT,
  image_url TEXT DEFAULT '', paper_image_url TEXT DEFAULT '',
  paper_image_urls TEXT DEFAULT '', has_figure INTEGER DEFAULT 0,
  cross_page INTEGER DEFAULT 0, image_scope TEXT DEFAULT '',
  image_regions TEXT DEFAULT '',
  created_at TEXT, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS review_plans (
  id INTEGER PRIMARY KEY, mistake_id INTEGER, user_id INTEGER,
  stage INTEGER DEFAULT 0, due_date TEXT, status TEXT DEFAULT 'pending',
  consecutive_correct INTEGER DEFAULT 0,
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS mistake_timeline (
  id INTEGER PRIMARY KEY, mistake_id INTEGER, event TEXT, detail TEXT,
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS practices (
  id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, question_ids TEXT,
  source TEXT, status TEXT DEFAULT 'ongoing',
  created_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS practice_records (
  id INTEGER PRIMARY KEY, user_id INTEGER, practice_id INTEGER, question_id INTEGER,
  answer TEXT, correct INTEGER, self_eval TEXT, duration INTEGER,
  needs_grade INTEGER DEFAULT 0, created_at TEXT
);
CREATE TABLE IF NOT EXISTS question_favorites (
  id INTEGER PRIMARY KEY, user_id INTEGER, question_id INTEGER,
  created_at TEXT DEFAULT (datetime('now','localtime')),
  UNIQUE(user_id, question_id)
);
CREATE TABLE IF NOT EXISTS user_settings (
  user_id INTEGER PRIMARY KEY, settings TEXT DEFAULT '{}',
  updated_at TEXT DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_mistakes_user ON mistakes(user_id, subject_id, mastery);
CREATE INDEX IF NOT EXISTS idx_plan_due ON review_plans(user_id, due_date, status);
CREATE INDEX IF NOT EXISTS idx_records_user ON practice_records(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_questions_subject ON questions(subject_id, difficulty);
"""

SUBJECTS = [
    (1, "math", "数学", "#4B63F0"), (2, "physics", "物理", "#7B5CF0"),
    (3, "chemistry", "化学", "#12B3A8"), (4, "chinese", "语文", "#F2705A"),
    (5, "english", "英语", "#F5A623"), (6, "biology", "生物", "#3FAE5A"),
    (7, "history", "历史", "#A67C52"), (8, "geography", "地理", "#3E9BD8"),
    (9, "politics", "政治", "#E0618C"),
]

# id, subject, parent, name, level, path, base_difficulty, related
KP = [
    (1, 1, None, "函数与导数", 1, "数学/函数与导数", 3.0, [6, 7]),
    (2, 1, 1, "二次函数", 2, "数学/函数与导数/二次函数", 3.0, [6]),
    (3, 1, 2, "图像与性质", 3, "数学/函数与导数/二次函数/图像与性质", 3.0, [4, 6]),
    (4, 1, 2, "解析式求法", 3, "数学/函数与导数/二次函数/解析式求法", 3.2, [3]),
    (5, 1, 2, "最值与范围", 3, "数学/函数与导数/二次函数/最值与范围", 3.6, [6]),
    (6, 1, 1, "一元二次不等式", 2, "数学/函数与导数/一元二次不等式", 3.4, [3, 5]),
    (7, 1, 1, "导数及其应用", 2, "数学/函数与导数/导数及其应用", 4.2, [5]),
    (8, 1, None, "解析几何", 1, "数学/解析几何", 3.8, [11]),
    (9, 1, 8, "直线与圆", 2, "数学/解析几何/直线与圆", 3.5, [10]),
    (10, 1, 8, "圆锥曲线", 2, "数学/解析几何/圆锥曲线", 4.4, [9]),
    (11, 2, None, "力学", 1, "物理/力学", 3.0, [14]),
    (12, 2, 11, "牛顿运动定律", 2, "物理/力学/牛顿运动定律", 3.2, [13]),
    (13, 2, 12, "牛顿第二定律应用", 3, "物理/力学/牛顿运动定律/牛顿第二定律应用", 3.4, [14]),
    (14, 2, 12, "受力分析", 3, "物理/力学/牛顿运动定律/受力分析", 3.0, [13]),
    (15, 2, 11, "运动学", 2, "物理/力学/运动学", 3.1, [13]),
    (16, 2, None, "电磁学", 1, "物理/电磁学", 3.6, [17]),
    (17, 2, 16, "电路分析", 2, "物理/电磁学/电路分析", 3.5, []),
    (18, 3, None, "化学反应", 1, "化学/化学反应", 3.0, [20]),
    (19, 3, 18, "氧化还原反应", 2, "化学/化学反应/氧化还原反应", 3.6, [22]),
    (20, 3, 19, "方程式配平", 3, "化学/化学反应/氧化还原反应/方程式配平", 3.8, [21]),
    (21, 3, 19, "电子转移计算", 3, "化学/化学反应/氧化还原反应/电子转移计算", 4.0, [20]),
    (22, 3, 18, "离子反应", 2, "化学/化学反应/离子反应", 3.2, [20]),
    (23, 4, None, "古诗文默写", 1, "语文/古诗文默写", 2.0, []),
    (24, 4, None, "现代文阅读", 1, "语文/现代文阅读", 3.2, []),
    (25, 5, None, "完形填空·上下文逻辑", 1, "英语/完形填空·上下文逻辑", 3.0, [26]),
    (26, 5, None, "语法填空", 1, "英语/语法填空", 3.0, [25]),
    (27, 6, None, "细胞代谢", 1, "生物/细胞代谢", 3.2, []),
    (28, 7, None, "中国近现代史", 1, "历史/中国近现代史", 2.8, []),
    (29, 8, None, "自然地理", 1, "地理/自然地理", 3.3, []),
    (30, 9, None, "经济生活", 1, "政治/经济生活", 2.9, []),
]

# (kp_ids, type, stem, options, answer, analysis, difficulty, source, rate)
QUESTIONS = [
    ([3], "解答", "已知二次函数 y = x² − 2x − 3，求其图像与 x 轴的交点坐标及顶点坐标。", [], "(−1,0),(3,0)；顶点(1,−4)", "配方得 y=(x−1)²−4，顶点(1,−4)；令 y=0 解得 x=−1 或 3。", 3, "12月月考", 0.62),
    ([3], "选择", "若二次函数 y = x² − 4x + m 的图像顶点在直线 y = −2 上，则 m 的值为（　）", ["m = 6", "m = 2", "m = −2", "m = 4"], "B", "配方 y=(x−2)²+m−4，令 m−4=−2 得 m=2。", 3, "AI变式题", 0.58),
    ([3], "填空", "抛物线 y = 2x² − 8x + 5 的对称轴方程为 ______。", [], "x = 2", "对称轴 x = −b/2a = 8/4 = 2。", 2, "同步题库", 0.74),
    ([3, 5], "解答", "求二次函数 y = −x² + 4x − 1 在区间 [0, 3] 上的最大值与最小值。", [], "最大值 3，最小值 −1", "顶点 x=2 在区间内，y(2)=3 最大；比较端点 y(0)=−1, y(3)=2，最小 −1。", 4, "期末模拟", 0.45),
    ([3], "选择", "二次函数 y = ax² + bx + c 的图像开口向下且过点 (0,1)，则下列一定正确的是（　）", ["a > 0", "c = 1", "b = 0", "顶点在第一象限"], "B", "过 (0,1) 代入得 c=1；开口向下只能推出 a<0。", 3, "同步题库", 0.66),
    ([4], "解答", "已知二次函数图像过点 (1,0)、(3,0) 且顶点纵坐标为 −4，求其解析式。", [], "y = (x−1)(x−3) = x²−4x+3（顶点 (2,−4)）", "由零点设交点式 y=a(x−1)(x−3)，顶点 x=2 代入得 −a=−4 故 a=1。", 4, "AI变式题", 0.48),
    ([5], "选择", "函数 y = x² − 2x + 3 在 [−1, 2] 上的值域是（　）", ["[2,6]", "[3,6]", "[2,3]", "[3,11]"], "A", "顶点 (1,2) 在区间内取最小 2；端点 y(−1)=6 最大。", 3, "同步题库", 0.61),
    ([6], "填空", "不等式 x² − (a+1)x + a < 0 的解集为 (1,3)，则实数 a = ______。", [], "3", "由根与系数关系 1+3=a+1 得 a=3。", 4, "12月月考", 0.52),
    ([6], "选择", "不等式 x² − 5x + 6 > 0 的解集是（　）", ["(2,3)", "(−∞,2)∪(3,+∞)", "(−∞,−3)∪(−2,+∞)", "R"], "B", "因式分解 (x−2)(x−3)>0，取两根之外。", 2, "同步题库", 0.79),
    ([6], "解答", "解关于 x 的不等式 x² − 2ax + a² − 1 < 0。", [], "a−1 < x < a+1", "配方 (x−a)² < 1，故 |x−a|<1。", 4, "期末模拟", 0.43),
    ([6], "选择", "若不等式 x² + mx + 1 ≥ 0 对一切实数 x 恒成立，则 m 的取值范围是（　）", ["[−2,2]", "(−∞,−2]∪[2,+∞)", "R", "∅"], "A", "判别式 Δ=m²−4≤0 得 −2≤m≤2。", 3, "高考真题", 0.57),
    ([7], "解答", "求函数 f(x) = x³ − 3x² + 2 的单调区间与极值。", [], "增区间 (−∞,0),(2,+∞)；减区间 (0,2)；极大 2，极小 −2", "f'(x)=3x(x−2)，令 f'=0 得 x=0,2，列表判断符号。", 4, "期末模拟", 0.41),
    ([9], "选择", "直线 3x − 4y + 5 = 0 与圆 x² + y² = 4 的位置关系是（　）", ["相离", "相切", "相交", "无法确定"], "C", "圆心到直线距离 d=5/5=1 < r=2，故相交。", 3, "同步题库", 0.63),
    ([10], "解答", "已知抛物线 y² = 4x 的焦点为 F，过 F 的直线交抛物线于 A、B，求弦长 |AB| 的最小值。", [], "4（通径）", "设直线斜率，联立后用焦点弦公式 |AB|=4/sin²θ，θ=90° 时最小为 4。", 5, "高考真题", 0.32),
    ([13], "解答", "质量为 2kg 的物体在水平面上受 6N 水平拉力，动摩擦因数 0.2，求加速度（g 取 10）。", [], "1 m/s²", "f=μmg=4N，F合=6−4=2N，a=F合/m=1 m/s²。", 3, "周测卷", 0.60),
    ([13], "选择", "质量 1kg 的物体受合力 4N 作用 2s，其动量变化量为（　）", ["2 kg·m/s", "4 kg·m/s", "8 kg·m/s", "16 kg·m/s"], "C", "Δp = F·t = 4×2 = 8 kg·m/s。", 2, "同步题库", 0.76),
    ([13], "解答", "倾角 30° 的斜面上，质量 2kg 的物体由静止下滑，摩擦因数 0.1，求 2s 末速度。", [], "约 8.3 m/s", "a = g(sin30°−μcos30°) ≈ 4.13 m/s²，v = at ≈ 8.3 m/s。", 4, "AI变式题", 0.44),
    ([13], "填空", "用 10N 水平力推 4kg 物体，加速度为 2m/s²，则摩擦力为 ______ N。", [], "2", "F−f=ma ⇒ f=10−4×2=2N。", 3, "同步题库", 0.68),
    ([14], "选择", "物体静止在粗糙斜面上，关于受力个数正确的是（　）", ["2 个", "3 个", "4 个", "5 个"], "B", "重力、支持力、静摩擦力共 3 个。", 2, "周测卷", 0.81),
    ([14], "解答", "画出物体在斜面上受水平推力 F 时的受力示意图，并写出沿斜面方向的平衡方程。", [], "Fcosθ = mgsinθ + f", "将 F 与重力沿斜面/垂直斜面正交分解。", 4, "同步题库", 0.49),
    ([15], "选择", "物体做匀加速直线运动，第 1s 内位移 2m，第 2s 内位移 6m，则加速度为（　）", ["2 m/s²", "4 m/s²", "6 m/s²", "8 m/s²"], "B", "Δx = aT² ⇒ 6−2 = a·1² ⇒ a=4。", 3, "高考真题", 0.55),
    ([20], "填空", "配平 KMnO₄ + HCl → KCl + MnCl₂ + Cl₂↑ + H₂O，Cl₂ 的化学计量数为 ______。", [], "5", "Mn +7→+2 得 5e⁻，Cl −1→0 失 1e⁻×2，最小公倍数 10，故 Cl₂ 系数为 5。", 4, "单元测", 0.47),
    ([20], "选择", "配平 Cu + HNO₃(稀) → Cu(NO₃)₂ + NO↑ + H₂O 后，Cu 与 NO 的系数比为（　）", ["1:1", "3:2", "2:3", "3:8"], "B", "3Cu + 8HNO₃ = 3Cu(NO₃)₂ + 2NO + 4H₂O。", 3, "同步题库", 0.58),
    ([20], "解答", "用化合价升降法配平：FeS₂ + O₂ → Fe₂O₃ + SO₂。", [], "4FeS₂ + 11O₂ = 2Fe₂O₃ + 8SO₂", "Fe +2→+3、S −1→+4，1 mol FeS₂ 共失 11e⁻；O₂ 得 4e⁻，最小公倍数 44。", 5, "期末模拟", 0.35),
    ([21], "选择", "反应 2KMnO₄ + 16HCl = 2KCl + 2MnCl₂ + 5Cl₂↑ + 8H₂O 中，转移电子数为（　）", ["5e⁻", "10e⁻", "16e⁻", "2e⁻"], "B", "2 mol Mn 各得 5e⁻，共转移 10e⁻。", 3, "同步题库", 0.62),
    ([22], "选择", "下列离子方程式书写正确的是（　）", ["铁与盐酸：2Fe+6H⁺=2Fe³⁺+3H₂↑", "碳酸钙与盐酸：CO₃²⁻+2H⁺=CO₂↑+H₂O", "氢氧化钡与硫酸：Ba²⁺+SO₄²⁻=BaSO₄↓", "钠与水：2Na+2H₂O=2Na⁺+2OH⁻+H₂↑"], "D", "A 应生成 Fe²⁺；B 中 CaCO₃ 不可拆；C 漏写 H⁺ 与 OH⁻ 生成水。", 4, "高考真题", 0.50),
    ([25], "选择", "The scientist's findings, though initially ___, were later confirmed by further experiments.", ["controversial", "consistent", "conventional", "conclusive"], "A", "though 表让步转折，与后文 confirmed 形成对照，选 controversial。", 3, "模拟卷", 0.59),
    ([25], "选择", "She had hoped to finish the report on time; ___, the data arrived a week late.", ["therefore", "however", "moreover", "otherwise"], "B", "前后为转折关系。", 2, "同步题库", 0.77),
    ([26], "填空", "By the time he arrived, the meeting ___ (end) already.", [], "had ended", "by the time + 过去时，主句用过去完成时。", 3, "同步题库", 0.64),
    ([23], "填空", "补写出下列句子空缺部分：____，使我不得开心颜。（李白《梦游天姥吟留别》）", [], "安能摧眉折腰事权贵", "注意「摧」「事」的写法。", 2, "默写练习", 0.72),
]

# 历史错题：(subject, kp, cause, type, difficulty, mastery, err_count, days_ago, stem, my, right, note)
SEED_MISTAKES = [
    (1, [3], "计算失误", "解答", 3, "未掌握", 3, 2, "已知二次函数 y = x² − 2x − 3，求其图像与 x 轴交点及顶点坐标。", "顶点 (1,−3)", "顶点 (1,−4)", "求顶点必须先配方，不能直接用常数项"),
    (1, [6], "思路卡壳", "填空", 4, "未掌握", 2, 3, "若不等式 x² − (a+1)x + a < 0 的解集为 (1,3)，求实数 a。", "空题未作答", "a = 3", ""),
    (1, [3], "概念不清", "选择", 3, "巩固中", 2, 5, "二次函数 y = ax²+bx+c 开口向下且过 (0,1)，下列一定正确的是？", "A", "B", ""),
    (1, [5], "审题偏差", "解答", 4, "未掌握", 1, 7, "求 y = −x²+4x−1 在 [0,3] 上的最大值与最小值。", "最大值 3", "最大值 3，最小值 −1", "漏看了要同时求最小值"),
    (2, [13], "概念不清", "解答", 3, "巩固中", 3, 4, "质量 2kg 物体受 6N 水平拉力，μ=0.2，求加速度。", "3 m/s²", "1 m/s²", "忘记减去摩擦力"),
    (2, [14], "审题偏差", "选择", 2, "已掌握", 1, 12, "物体静止在粗糙斜面上，受力个数为？", "C", "B", ""),
    (3, [20], "计算失误", "填空", 4, "未掌握", 2, 5, "配平 KMnO₄ + HCl → …，Cl₂ 的化学计量数是多少？", "2", "5", ""),
    (3, [20], "思路卡壳", "选择", 3, "巩固中", 1, 9, "配平 Cu + HNO₃(稀) 后 Cu 与 NO 的系数比？", "A", "B", ""),
    (3, [22], "概念不清", "选择", 4, "未掌握", 1, 14, "下列离子方程式书写正确的是？", "B", "D", "CaCO₃ 不能拆成离子"),
    (5, [25], "知识遗忘", "选择", 3, "已掌握", 1, 18, "The findings, though initially ___, were later confirmed…", "B", "A", ""),
    (5, [26], "表达不规范", "填空", 3, "巩固中", 1, 21, "By the time he arrived, the meeting ___ (end) already.", "ended", "had ended", ""),
    (1, [9], "思路卡壳", "选择", 3, "巩固中", 1, 25, "直线 3x−4y+5=0 与圆 x²+y²=4 的位置关系是？", "B", "C", ""),
]


def _ensure_columns(c):
    """幂等补列：线上已有 SQLite 库不能重建（会丢真实错题），这里只做增量迁移。

    题目原图保留功能为 ocr_questions / mistakes 增加了若干列，老库缺列时
    INSERT 会直接报错，因此启动时检查一次并 ALTER TABLE。
    """
    plan = {
        "papers": {
            "selections": "TEXT DEFAULT '[]'",
            "crop_only": "INTEGER DEFAULT 0",
        },
        "questions": {
            "grading_policy": "TEXT DEFAULT ''",
            "key_points": "TEXT DEFAULT '[]'",
            "material": "TEXT DEFAULT ''",
        },
        "practice_records": {
            "needs_grade": "INTEGER DEFAULT 0",
        },
        "ocr_questions": {
            "grading_policy": "TEXT DEFAULT ''",
            "key_points": "TEXT DEFAULT '[]'",
            "material": "TEXT DEFAULT ''",
            "paper_image_url": "TEXT DEFAULT ''",
            "paper_image_urls": "TEXT DEFAULT ''",
            "has_figure": "INTEGER DEFAULT 0",
            "cross_page": "INTEGER DEFAULT 0",
            "bbox": "TEXT DEFAULT ''",
            "image_scope": "TEXT DEFAULT ''",
            "image_regions": "TEXT DEFAULT ''",
        },
        "mistakes": {
            "grading_policy": "TEXT DEFAULT ''",
            "image_url": "TEXT DEFAULT ''",
            "paper_image_url": "TEXT DEFAULT ''",
            "paper_image_urls": "TEXT DEFAULT ''",
            "has_figure": "INTEGER DEFAULT 0",
            "cross_page": "INTEGER DEFAULT 0",
            "image_scope": "TEXT DEFAULT ''",
            "image_regions": "TEXT DEFAULT ''",
        },
    }
    for table, cols in plan.items():
        existing = {r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)}
        for name, decl in cols.items():
            if name not in existing:
                c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, name, decl))
                print("[DB] 补列 %s.%s" % (table, name))


def init_db(force=False):
    c = get_conn()
    try:
        if force:
            for t in ["practice_records", "practices", "mistake_timeline", "review_plans",
                      "mistakes", "ocr_questions", "papers", "questions",
                      "knowledge_points", "subjects", "users"]:
                c.execute(f"DROP TABLE IF EXISTS {t}")
        c.executescript(SCHEMA)
        _ensure_columns(c)
        if c.execute("SELECT COUNT(*) FROM subjects").fetchone()[0] == 0:
            _seed(c)
        c.commit()
    finally:
        c.close()


def _seed(c):
    c.executemany("INSERT INTO subjects(id,code,name,color) VALUES(?,?,?,?)", SUBJECTS)
    c.execute("""INSERT INTO users(id,openid,nickname,grade,textbook_version,daily_quota,quota_used,intervals)
                 VALUES(1,'demo_openid_001','毛豆','高二','人教版',10,4,'[1,3,7,15,30]')""")
    c.executemany("""INSERT INTO knowledge_points(id,subject_id,parent_id,name,level,path,difficulty_base,related_ids)
                     VALUES(?,?,?,?,?,?,?,?)""",
                  [(a, b, d_, e, f, g, h, jdump(i2)) for a, b, d_, e, f, g, h, i2 in KP])
    c.executemany("""INSERT INTO questions(subject_id,kp_ids,question_type,stem,options,answer,analysis,
                     difficulty,source,tags,correct_rate) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                  [(_kp_subject(k[0][0]), jdump(k[0]), k[1], k[2],
                    jdump(k[3]), k[4], k[5], k[6], k[7], jdump(["易错", "高频"]), k[8])
                   for k in QUESTIONS])

    # 演示试卷 + OCR 暂存题（供 /papers/{id}/recognize 使用）
    c.execute("""INSERT INTO papers(id,user_id,name,exam_type,exam_date,image_urls,status)
                 VALUES(1,1,'12月月考_数学','月考',?,?, 'uploaded')""",
              (dstr(today()), jdump(["cos://demo/paper_math_p2.jpg"])))

    # 历史错题 + 复习计划 + 时间轴
    for i, m in enumerate(SEED_MISTAKES, start=1):
        subj, kps, cause, qtype, diff, mastery, errs, days, stem, my, right, note = m
        created = dstr(today() - datetime.timedelta(days=days))
        c.execute("""INSERT INTO mistakes(id,user_id,paper_id,q_no,question_id,stem,my_answer,right_answer,
                     subject_id,kp_ids,cause,sub_cause,question_type,difficulty,mastery,error_count,note,
                     fingerprint,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (i, 1, 1, str(10 + i), None, stem, my, right, subj, jdump(kps), cause, "", qtype,
                   diff, mastery, errs, note, _fingerprint(stem), created, created))
        # 复习计划：前 3 条逾期/今日待复习，其余按状态分布
        if mastery != "已掌握":
            due = today() + datetime.timedelta(days=(-1 if i == 1 else 0 if i in (2, 5, 7) else i % 5))
            stage = 2 if mastery == "巩固中" else 1
            c.execute("""INSERT INTO review_plans(mistake_id,user_id,stage,due_date,status,consecutive_correct)
                         VALUES(?,?,?,?,?,?)""", (i, 1, stage, dstr(due), "pending", 1 if mastery == "巩固中" else 0))
            c.execute("INSERT INTO mistake_timeline(mistake_id,event,detail,created_at) VALUES(?,?,?,?)",
                      (i, "录入错题", f"来源：演示试卷第 {10+i} 题 · 错因：{cause}", created))
            if errs >= 2:
                c.execute("INSERT INTO mistake_timeline(mistake_id,event,detail,created_at) VALUES(?,?,?,?)",
                          (i, "复习仍出错", f"第 {errs-1} 次复习未通过，掌握度维持「{mastery}」",
                           dstr(today() - datetime.timedelta(days=max(1, days - 2)))))

    # 近 6 周练习流水（正确率逐周提升）
    random.seed(42)
    qids = [r[0] for r in c.execute("SELECT id FROM questions").fetchall()]
    rates = [0.60, 0.65, 0.68, 0.72, 0.75, 0.78]
    rid = 0
    for w, rate in enumerate(rates):
        for _ in range(8 if w < 5 else 6):
            rid += 1
            dt = today() - datetime.timedelta(days=(5 - w) * 7 + random.randint(0, 6))
            correct = 1 if random.random() < rate else 0
            c.execute("""INSERT INTO practice_records(id,user_id,practice_id,question_id,answer,correct,
                         self_eval,duration,created_at) VALUES(?,?,?,?,?,?,?,?,?)""",
                      (rid, 1, 100 + w, random.choice(qids), "B" if correct else "A", correct,
                       "完全会" if correct else "仍不会", random.randint(45, 210), dstr(dt)))


def _kp_subject(kp_id):
    for row in KP:
        if row[0] == kp_id:
            return row[1]
    return 1


def _fingerprint(text):
    """题干归一化指纹，用于同题去重。"""
    import re
    s = re.sub(r"[\s，。、（）()：:；;？?！!．.＋+\-−=＝]", "", str(text or ""))
    return s[:120]


if __name__ == "__main__":
    import sys
    init_db(force="--force" in sys.argv)
    c = get_conn()
    for t in ["subjects", "knowledge_points", "questions", "mistakes", "review_plans", "practice_records"]:
        print(f"{t:20s} {c.execute('SELECT COUNT(*) FROM ' + t).fetchone()[0]:>5d}")
    c.close()
