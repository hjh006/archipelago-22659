# 独立试做记录

2026-12-24，UTC。试做模型在任务创建时指定为 **GPT-6.3 Astra**（`gpt-6.3-astra`，Ultra）。记录使用的模型标识，不推断未公开的后端构建号。独立上下文没有继承出题对话。发给作答者的任务材料只有冻结的 [题面](TASK.md) 和 [起始工程](starter/) 三个文件。作答和评测分目录，共用计算机，未设置操作系统级隔离。参考解、评分器、隐藏用例和其他答案未作为输入提供。未调取或附带私有会话、思维过程或任何账号标识。

## 复查顺序

1. 独立校准后冻结题面和三份源文件，见 [输入哈希](evidence/frozen.sha256)。以非空半开区间、任意交叠、在线整批替换作为契约。答题者只需按题面完成一份工作副本。
2. [原始作答](trial/) 含完整五个文件。试做采用按中位起点划分的中心区间树，每个内部节点保留两种顺序。参考解采用最大终点树。两者独立实现。 [trial.patch](trial.patch) 为起始工程到原样作答的机械差异。提交的五个文件均与独立作答目录逐字节一致。
3. 在项目根目录运行下列命令。前三行仅用于检查补丁能否重建答案。没有 patch 时直接从第四行运行。完整报告的 `submissions.trial` 记录逐步输入、断言、状态、分值及独立基准数据。

```sh
mkdir trial_replay && cp starter/*.py trial_replay/
patch -p1 -d trial_replay < trial.patch
diff -rq trial_replay trial
python3 -B -m unittest discover -s trial -v
python3 verify.py --all --trial trial
python3 bench.py --trial trial
python3 audit.py
python3 -B -m tests.gate_regression
```

## 同一量表的真实结果

| 维度 | 试做得分 | 核对位置与依据 |
|---|---:|---|
| 行为正确 | 30 / 30 | 6 组共 13 个场景、925 步无分歧。见 groups、cases。 |
| 性能改善 | 25 / 25 | performance.gates 四项均为 true。短读开片 439 对 405,696。 |
| 边界回归 | 5 / 5 | margins 五个边界均正常。 |
| 代码质量 | 15 / 15 | 跨实例隔离、接口和设计、原子变更与计数通过。 |
| 测试质量 | 15 / 15 | 7 个新增测试及 1 个原测试均通过，四个表层变异都有断言捕获。 |
| 修改范围 | 5 / 5 | 两个只读文件未改，仅替换 planner.py 并增加两份文件。 |
| 代码规范 | 5 / 5 | Python 编译和空白检查通过。 |

自动评分合计 **100 / 100**，未触发阻断。参考解也为 100，原版为 54。详见[判分日志](evidence/verify_trial.txt)、[机器报告](evidence/report.json)、[单测日志](evidence/trial.txt)及[独立计时](evidence/bench_trial.txt)。评分时的计时与独立计时是两次实跑，不混用样本。评分器复核修正了继承接口、空测试和空文档的判断，重新实跑，成绩未变。题面、解法、阈值、负载始终保持不变。

代码复查要点为半开边界在中心左右的剪枝方向、更新后移除旧 ID、非空批次的维护量为删除数加全部活跃片数，以及极端重叠时的线性输出。试做测试检查了端点、遮盖恢复、拆合和稀疏读取，均有对具体期望值或实际开片数的断言。记录来自 AI 辅助开发和自动验证，未声称外部人工审核。答卷的真实覆盖仍应结合设计和测试逐项审查。单次试做得分不能代表一般难度或其他模型通过率。

## 试做工作副本 SHA-256

```text
5b72ad71e68241a73ad855e91b62357f21651833173a08102bece47f2d5bad7b  trial/DESIGN.md
e326135442a0406dc7fefd3fe444e93ffe2fa2d4a0f0d4ed611a6bb220f186bc  trial/planner.py
eee00f5a7c9afec600e554eee6c60733de13d7269887dbf680f4b5f3cb9e28de  trial/table.py
0aca6ca5864b624d2c89c95f6ea23c274191a6fb48ff9567123f56288970db2d  trial/test_candidate.py
63f0a0279d44ed4e187feea9de46ef70e1a4ac6fa5d52bdb19625238a705f9fd  trial/test_smoke.py
```
