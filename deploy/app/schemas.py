"""请求体模型（Pydantic v1/v2 兼容写法）。"""
from typing import List, Optional
from pydantic import BaseModel, Field


class SelectionBox(BaseModel):
    """用户拍完照后在预览图上手动圈出的一道错题区域。

    bbox 为把该页图片宽/高分别归一化到 0~1000 后的 [x1,y1,x2,y2]；
    group>0 表示与其它同组框合并成一道题（跨页题），0 表示单独成题。
    """
    page_index: int = 1
    bbox: List[float] = Field(default_factory=list)
    group: int = 0


class UploadPaperReq(BaseModel):
    user_id: int = 1
    name: str
    exam_type: str = "月考"
    exam_date: Optional[str] = None
    image_urls: List[str] = Field(default_factory=list)
    selections: List[SelectionBox] = Field(default_factory=list)
    # 前端已把每道题裁成独立小图，image_urls 就是裁剪图列表，整页原图没有上传。
    # 此时服务端按「一图一题」识别，题图直接指向上传的裁剪图。
    crop_only: bool = False


class RecognizeReq(BaseModel):
    user_id: int = 1
    mode: str = "整卷扫描"


class ConfirmItem(BaseModel):
    ocr_id: int
    selected: bool = True
    stem: Optional[str] = None
    my_answer: Optional[str] = None
    right_answer: Optional[str] = None
    subject_id: Optional[int] = None
    kp_ids: Optional[List[int]] = None
    cause: Optional[str] = None
    question_type: Optional[str] = None
    difficulty: Optional[int] = None
    note: Optional[str] = None


class ConfirmMistakesReq(BaseModel):
    user_id: int = 1
    paper_id: int
    items: List[ConfirmItem]


class TagUpdateReq(BaseModel):
    kp_ids: Optional[List[int]] = None
    cause: Optional[str] = None
    question_type: Optional[str] = None
    difficulty: Optional[int] = None
    note: Optional[str] = None


class PracticeGenerateReq(BaseModel):
    user_id: int = 1
    mistake_ids: List[int] = Field(default_factory=list)
    kp_ids: List[int] = Field(default_factory=list)
    size: int = 5


class SubmitAnswerReq(BaseModel):
    user_id: int = 1
    practice_id: int
    question_id: int
    answer: str = ""
    self_eval: Optional[str] = None      # 完全会 / 部分会 / 仍不会（主观题）
    duration: int = 0
    mistake_id: Optional[int] = None    # 错题再练时回写复习计划


class GradeFinalizeReq(BaseModel):
    """自评 / 申诉回填：把唯一可信的判定结果写入流水并驱动复习回写。"""
    user_id: int = 1
    practice_id: int
    question_id: int
    correct: bool
    mistake_id: Optional[int] = None
    reason: str = ""            # self_eval / appeal
    duration: int = 0


class QuestionGradingReq(BaseModel):
    """入库时预生成采分点；也支持人工核定后直接覆盖。"""
    key_points: Optional[List[str]] = None
    material: Optional[str] = None
    grading_policy: Optional[str] = None


class ReviewSubmitReq(BaseModel):
    user_id: int = 1
    mistake_id: int
    correct: bool
    self_eval: Optional[str] = None
    duration: int = 0


class ExportPaperReq(BaseModel):
    user_id: int = 1
    mistake_ids: List[int] = Field(default_factory=list)
    kp_ids: List[int] = Field(default_factory=list)
    include_answer: bool = False
    title: str = "错题重做卷"
    # 发布平台会把 sharecode 当作访问凭据消费掉，GET 转发到后端时可能被剥离；
    # 组卷时随 body 一并缓存，保证打印页里的题目原图链接仍带凭据。
    sharecode: str = ""


class WxLoginReq(BaseModel):
    code: str
    platform: str = "mp-weixin"


class WxH5LoginReq(BaseModel):
    """H5 端登录：网页授权 code，或免资质的游客会话"""
    code: str = ""
    platform: str = "h5-guest"


class UploadImageReq(BaseModel):
    data: str                       # base64（可带 data:image/jpeg;base64, 前缀）
    name: str = "paper.jpg"


class QuestionActionReq(BaseModel):
    """题库题目上的操作：收藏 / 加入错题本。"""
    user_id: int = 1
    cancel: bool = False


class SettingsUpdateReq(BaseModel):
    """「我的」页设置项持久化。"""
    user_id: int = 1
    key: str
    value: str = ""
