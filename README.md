# 岛链映射表

一题独立、离线的性能优化评测。短读原本打开全部分片，目标是在持续迁移中跳过无关片，同时保留版本优先级、删除标记、拆合及边界语义。全套使用合成数据，限内存与单线程，不模拟外部存储延迟。

## 复跑

在可写的干净副本根目录，使用 CPython 3.12 与标准库。实测版本见 [环境记录](evidence/environment.txt)。不需要安装依赖、账号、网络或外部服务。只运行已审阅的答卷，评测器会执行其 Python 代码，不提供不可信代码沙箱。

```sh
python3 verify.py --all
python3 verify.py --all --trial trial
python3 bench.py
python3 bench.py --trial trial
python3 audit.py
```

1. 第一条验证冻结文件和原版、参考、三个故障对照。第二条附加独立答卷，覆盖根目录 `report.json`。检查 `submissions` 和 `negative_controls`。所有功能场景按序保留输入、期望、实际及状态码，失败场景停在首个分歧，其他场景继续。全部正常时进程退出 0，原版及故障对照自身不达标符合预期。
2. 两次独立性能运行分别写 `bench_results.json` 和 `bench_trial.json`。命令会输出七轮完整计时、统计、内存与门槛判定。评分命令另有独立配对计时，时间值不会与单跑完全相同。不要在同一目录并行写同名报告。
3. `audit.py` 复算 `evidence/` 中留存的轮次、开片、指标与分数，随后让每套实现额外回放种子 88000 至 88127。每套实跑 26,368 个操作。它不改写历史日志。测量有波动，以同一配对实验的原版为分母。

## 材料和盲测边界

| 路径 | 用途 |
|---|---|
| [TASK.md](TASK.md)、`starter/` | 仅把这两项复制到全新、隔离的作答环境。starter 内有 planner.py、固定的 table.py 和 test_smoke.py。 |
| `solution/`、[reference.patch](reference.patch) | 完整可执行的参考工作副本和从 starter 到该副本的统一差异。设计说明与新增测试在 DESIGN.md、test_candidate.py。 |
| `trial/`、[TRIAL.md](TRIAL.md)、[trial.patch](trial.patch) | 独立试做原样工作副本及试做说明。作答者不接触评测器、答案和其他试做。 |
| `tests/` | oracle.py 独立全扫判定，cases.py 构造输入，engine.py 负责回放与故障注入，margins.py 检查边界和隔离，quality.py 检查范围及测试变异，gate_regression.py 检查评分器自身，__init__.py 为包入口。 |
| [RUBRIC.md](RUBRIC.md)、[BLOCKING.md](BLOCKING.md) | 逐项得分、必要人工可读检查和阻断规则。 |
| `verify.py`、`bench.py`、`calibrate.py`、`audit.py` | 评分、性能对照、独立门槛校准、证据复算。 |
| `evidence/` | [命令](evidence/commands.txt)、环境、校准、两次冻结清单、原版及两份答卷单测、两次验证和两组基准的原始文本、详细 JSON、追加核验日志。 |
| [SOURCES.md](SOURCES.md) | 来源、使用条件与边界。 |

解题者进入 starter 工作目录执行 `python3 -B -m unittest discover -v`。收件后在独立评测环境执行 `python3 verify.py --all --trial 相对或绝对目录`。另可在参考解或试做目录单跑 `python3 -B -m unittest -v test_candidate`。若本机已有 patch，在项目根目录运行下列可选命令能从原版重建参考副本，常规评分直接加载 solution，无需此工具。

```sh
mkdir replay
cp starter/*.py replay/
patch -p1 -d replay < reference.patch
diff -rq replay solution
```

另可运行 `python3 -B -m tests.gate_regression`，检查评分器是否支持合法继承、阻断空材料，以及是否将变异识别误设为通过条件。测试覆盖和设计内容仍须逐项人工复核。

## 门槛如何确定

出题阶段先跑 `python3 -B calibrate.py`。种子 91377 的独立校准仅用 1,024 个等宽不重叠片、128 个短查和 3 个广查。七轮短查中位数分别为原版 9,813,350 ns、纯线性元数据过滤 2,888,602 ns、只适用于不重叠片的二分控制 173,440 ns，短查开片数分别为 131,072、113、113。故将短查计时目标定为至少 8 倍提速，排除只过滤元数据的方案，同时给任意重叠留余地。3% 开片上限也允许少量误取。广查必须读全，2.5 倍限制异常退化。全流程应至少节省 15%，约束过度重建。这些是冻结的工程取舍，不代表生产服务承诺。校准控制不能处理任意包含关系，不参与正式评分。原始记录见 [calibration.txt](evidence/calibration.txt)。

正式种子 734571。2,048 个基础片上叠加 65 个迁移与长覆盖片。执行初次载入及四批同 ID 替换，每批替换六片，穿插 192 个短查、4 个覆盖全部片的广查。两种实现共享同一批输入，先各预热一轮，再逐轮交换先后顺序各测七次。perf_counter_ns 只包围 apply 和 read，各步在计时后核对结果。总时包括表内校验，索引耗时是 apply 的子项，不重复计入。MAD 为各轮到中位数距离的中位数。另在关闭计时评分的独立遍历中使用 tracemalloc，报告已准备好输入后 Python 跟踪到的分配峰值，含少量测试记录开销，不代表进程 RSS。

## 留存实测

下表来自 [原版与参考七轮](evidence/bench.txt) 和 [原版与答卷七轮](evidence/bench_trial.txt)。时间单位为毫秒，四舍五入到三位。总中位数由每轮总计计算，不将各项中位数相加。

| 配对实现 | 短查中位 ± MAD | 广查中位 ± MAD | 索引维护中位 | 总时中位 ± MAD | 峰值字节 |
|---|---:|---:|---:|---:|---:|
| 原版 A | 33.934 ± 0.599 | 7.607 ± 0.491 | 0.086 | 42.877 ± 0.833 | 1,285,344 |
| 参考解 A | 1.106 ± 0.057 | 6.161 ± 0.142 | 3.619 | 11.906 ± 0.268 | 1,387,012 |
| 原版 B | 33.209 ± 0.360 | 7.535 ± 0.197 | 0.094 | 42.028 ± 0.755 | 1,285,344 |
| 独立试做 B | 0.460 ± 0.032 | 6.811 ± 0.200 | 3.065 | 11.361 ± 0.216 | 1,342,004 |

两组短查累计开片均由 405,696 降至 439，广查均为 8,452。代价是批量重建，逻辑维护量从 2,161 增至 10,589，索引维护时间及跟踪内存增加。不能推断频繁小写、满重叠或其他机器上的相同收益。参考解用最大终点树，试做用中心区间树，详见各自的设计说明。

在留存的 [完整报告](evidence/report.json) 中查看 `submissions.solution.cases` 或 `submissions.trial.cases`。每套共 13 个主场景、925 个操作，另有五项边界和一次跨表交错检查。两份 [基准明细 A](evidence/bench_results.json) 和 [基准明细 B](evidence/bench_trial.json) 中，按 epochs 展平查询，再与 rounds 下的 reads 顺次对应。每条为耗时、打开数量、字典编号，通过 opened_dictionary 的该下标取得实际 ID 序列。updates 每条为整批耗时、索引耗时和逻辑维护量。独立判分、测试变异及故障的首个反例见 [核验日志](evidence/verify_trial.txt) 与 [追加审计](evidence/audit.txt)。
