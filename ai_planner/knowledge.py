"""Knowledge graph for 国考行测.

Coverage rationale:
- 言语理解：逻辑填空 + 片段阅读 + 语句表达 (~40 题)
- 数量关系：核心 7 类题型 (~15 题)
- 判断推理：图形+定义+类比+逻辑 (~40 题)
- 资料分析：核心运算 + 题型 (~20 题)
- 常识判断：高频 5 大领域 (~20 题)

Weights are tuned to recent 国考 frequency. Difficulty is the *learning* difficulty,
not the test difficulty (some 'easy-to-test' points need careful learning).
"""
from __future__ import annotations

from .models import Difficulty, KnowledgePoint, Module


def _kp(
    id: str,
    module: Module,
    name: str,
    *,
    desc: str = "",
    diff: Difficulty = Difficulty.MEDIUM,
    minutes: int = 5,
    prereq: list[str] | None = None,
    weight: float = 1.0,
    tags: list[str] | None = None,
) -> KnowledgePoint:
    return KnowledgePoint(
        id=id,
        module=module,
        name=name,
        description=desc,
        difficulty=diff,
        estimated_minutes=minutes,
        prerequisites=prereq or [],
        exam_weight=weight,
        tags=tags or [],
    )


def build_knowledge_graph() -> list[KnowledgePoint]:
    kps: list[KnowledgePoint] = []

    # ---------------- 言语理解
    kps += [
        _kp("yanyu.cijuxuanci.jichu", Module.YANYU, "实词辨析基础",
            desc="近义实词的语义轻重、范围、搭配", weight=3.0, minutes=5,
            tags=["逻辑填空", "高频"]),
        _kp("yanyu.cijuxuanci.chengyu", Module.YANYU, "成语辨析",
            desc="高频成语含义与使用语境", weight=3.5, minutes=6,
            prereq=["yanyu.cijuxuanci.jichu"], tags=["逻辑填空", "高频"]),
        _kp("yanyu.cijuxuanci.guanlianci", Module.YANYU, "关联词与逻辑提示",
            desc="转折/递进/因果关联词在填空中的指示作用", weight=2.5, minutes=4,
            tags=["逻辑填空"]),
        _kp("yanyu.pianduan.zhutiju", Module.YANYU, "片段阅读·主旨概括",
            desc="找中心句、归纳主旨", weight=4.0, minutes=6, diff=Difficulty.MEDIUM,
            tags=["片段阅读", "高频"]),
        _kp("yanyu.pianduan.yitui", Module.YANYU, "片段阅读·意图推断",
            desc="作者目的、隐含意图", weight=3.0, minutes=6,
            prereq=["yanyu.pianduan.zhutiju"], tags=["片段阅读"]),
        _kp("yanyu.pianduan.xijie", Module.YANYU, "片段阅读·细节判断",
            desc="原文细节核对、避免主观增减", weight=2.0, minutes=5,
            tags=["片段阅读"]),
        _kp("yanyu.yujubiaoda.paixu", Module.YANYU, "语句排序",
            desc="抓首句、关联词、指代", weight=2.0, minutes=5, diff=Difficulty.HARD,
            tags=["语句表达"]),
        _kp("yanyu.yujubiaoda.tianru", Module.YANYU, "语句填入",
            desc="承上启下的衔接句选择", weight=1.5, minutes=4,
            tags=["语句表达"]),
    ]

    # ---------------- 数量关系
    kps += [
        _kp("shuliang.jichu.shipinlu", Module.SHULIANG, "基础·十字交叉法",
            desc="混合比例问题的快速求解", weight=2.0, minutes=6, diff=Difficulty.MEDIUM),
        _kp("shuliang.xingcheng", Module.SHULIANG, "行程问题",
            desc="相遇追及、流水行船、火车过桥", weight=3.0, minutes=8, diff=Difficulty.HARD,
            tags=["核心题型"]),
        _kp("shuliang.gongcheng", Module.SHULIANG, "工程问题",
            desc="设特值法、效率比", weight=2.5, minutes=6, diff=Difficulty.MEDIUM,
            tags=["核心题型"]),
        _kp("shuliang.jingji", Module.SHULIANG, "经济利润问题",
            desc="折扣、利润率、分段计费", weight=2.0, minutes=6,
            tags=["核心题型"]),
        _kp("shuliang.paileizuhe", Module.SHULIANG, "排列组合",
            desc="加法/乘法原理、捆绑插空", weight=2.5, minutes=8, diff=Difficulty.HARD,
            tags=["核心题型"]),
        _kp("shuliang.gailv", Module.SHULIANG, "概率问题",
            desc="古典概型、独立事件", weight=1.5, minutes=6, diff=Difficulty.HARD,
            prereq=["shuliang.paileizuhe"]),
        _kp("shuliang.jihe", Module.SHULIANG, "几何问题",
            desc="平面几何 + 立体几何高频考点", weight=1.5, minutes=7, diff=Difficulty.MEDIUM),
        _kp("shuliang.rongchi", Module.SHULIANG, "容斥原理",
            desc="两集合、三集合容斥", weight=1.5, minutes=5),
    ]

    # ---------------- 判断推理
    kps += [
        _kp("panduan.tuxing.weizhi", Module.PANDUAN, "图形推理·位置类",
            desc="平移、旋转、翻转", weight=3.0, minutes=5,
            tags=["图形推理", "高频"]),
        _kp("panduan.tuxing.yangshi", Module.PANDUAN, "图形推理·样式类",
            desc="加减同异、黑白叠加", weight=3.0, minutes=5,
            tags=["图形推理"]),
        _kp("panduan.tuxing.shuliang", Module.PANDUAN, "图形推理·数量类",
            desc="点线面角素的数量规律", weight=2.5, minutes=6, diff=Difficulty.HARD,
            tags=["图形推理"]),
        _kp("panduan.tuxing.kongjian", Module.PANDUAN, "图形推理·空间重构",
            desc="折纸盒、三视图", weight=2.0, minutes=7, diff=Difficulty.HARD,
            tags=["图形推理"]),
        _kp("panduan.dingyi.danrenwu", Module.PANDUAN, "定义判断·单定义",
            desc="抓主体、客体、目的、方式", weight=3.5, minutes=5,
            tags=["定义判断", "高频"]),
        _kp("panduan.dingyi.duorenwu", Module.PANDUAN, "定义判断·多定义",
            desc="多个并列定义的快速比对", weight=1.5, minutes=5,
            prereq=["panduan.dingyi.danrenwu"]),
        _kp("panduan.leibi.yuyi", Module.PANDUAN, "类比推理·语义关系",
            desc="近反义、比喻、感情色彩", weight=2.0, minutes=4,
            tags=["类比推理"]),
        _kp("panduan.leibi.luoji", Module.PANDUAN, "类比推理·逻辑关系",
            desc="种属、组成、对应、因果", weight=2.5, minutes=4,
            tags=["类比推理"]),
        _kp("panduan.luoji.bizhan", Module.PANDUAN, "逻辑判断·必然性推理",
            desc="直言/复言命题、三段论", weight=2.5, minutes=8, diff=Difficulty.HARD,
            tags=["逻辑判断"]),
        _kp("panduan.luoji.kerany", Module.PANDUAN, "逻辑判断·可能性推理",
            desc="削弱加强、前提假设", weight=3.5, minutes=8, diff=Difficulty.HARD,
            prereq=["panduan.luoji.bizhan"], tags=["逻辑判断", "高频"]),
    ]

    # ---------------- 资料分析
    kps += [
        _kp("ziliao.gainian.zengzhanglu", Module.ZILIAO, "增长率与增长量",
            desc="基期/现期、同比/环比、增长量公式", weight=4.0, minutes=6,
            tags=["资料分析", "必考"]),
        _kp("ziliao.gainian.bizhong", Module.ZILIAO, "比重与平均数",
            desc="比重变化判断、平均数变化", weight=3.5, minutes=6,
            prereq=["ziliao.gainian.zengzhanglu"], tags=["资料分析", "必考"]),
        _kp("ziliao.gainian.beishu", Module.ZILIAO, "倍数与翻番",
            desc="是几倍 vs 多几倍、翻番", weight=2.0, minutes=4),
        _kp("ziliao.suanfa.sucha", Module.ZILIAO, "速算·首数法尾数法",
            desc="估算技巧降低计算量", weight=3.0, minutes=5,
            tags=["技巧"]),
        _kp("ziliao.suanfa.fenshu", Module.ZILIAO, "速算·分数比较",
            desc="分子分母同向变化的比较法", weight=2.5, minutes=5),
        _kp("ziliao.tixing.zonghe", Module.ZILIAO, "综合分析题",
            desc="资料分析最后一道大题的快速排除法", weight=2.0, minutes=8,
            prereq=["ziliao.gainian.zengzhanglu", "ziliao.gainian.bizhong"]),
    ]

    # ---------------- 常识判断
    kps += [
        _kp("changshi.zhengzhi.shijinping", Module.CHANGSHI, "习近平新时代思想",
            desc="二十大报告、关键论述", weight=3.0, minutes=6,
            tags=["政治", "时政高频"]),
        _kp("changshi.falv.xianfa", Module.CHANGSHI, "宪法与法律基础",
            desc="宪法、民法典核心条款", weight=2.5, minutes=6, tags=["法律"]),
        _kp("changshi.falv.xingzheng", Module.CHANGSHI, "行政法",
            desc="行政处罚、行政许可、行政复议", weight=2.0, minutes=6, tags=["法律"]),
        _kp("changshi.jingji.hongguan", Module.CHANGSHI, "宏观经济",
            desc="GDP、CPI、财政货币政策", weight=1.5, minutes=5, tags=["经济"]),
        _kp("changshi.keji.qianyan", Module.CHANGSHI, "前沿科技",
            desc="航天、量子、AI 等年度重大科技事件", weight=2.0, minutes=5,
            tags=["科技", "时政"]),
        _kp("changshi.renwen.lishi", Module.CHANGSHI, "中国历史",
            desc="重大事件、朝代更迭、文化常识", weight=1.5, minutes=6, tags=["人文"]),
        _kp("changshi.renwen.dili", Module.CHANGSHI, "中国地理",
            desc="行政区划、地形地貌、气候", weight=1.0, minutes=5, tags=["人文"]),
    ]

    return kps


# Eagerly built singleton — cheap, fully in-memory.
KNOWLEDGE_GRAPH: list[KnowledgePoint] = build_knowledge_graph()
KP_INDEX: dict[str, KnowledgePoint] = {kp.id: kp for kp in KNOWLEDGE_GRAPH}


def kps_by_module(module: Module) -> list[KnowledgePoint]:
    return [kp for kp in KNOWLEDGE_GRAPH if kp.module == module]


def get_kp(kp_id: str) -> KnowledgePoint:
    return KP_INDEX[kp_id]
