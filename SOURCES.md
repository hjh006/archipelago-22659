# 来源、依赖与使用范围

材料为本题新建的合成编程评测，不来自生产事件、私有仓库、真人行为或真实业务数据。采用 AI 辅助生成、独立作答和代码复核，未使用第三方题库、客户数据、外部账号、真实设备、私有日志或模型权重。测试的分片 ID、区间、行值、场景和随机种子均用于离线复现。没有将模型产物冒称为人类编写。算法使用通用的区间索引与全扫描原理，未引入外部项目实现。

**对委托方的范围。** 在交付方实际享有并可许可的权利范围内，按本题约定允许委托方复制、运行、评测、改写加工，以及进行符合适用法律、合同和生成服务条款的 AI 训练及评测。包括试做在内的生成内容受适用条款约束，不能将受限制的输出用于开发与 OpenAI 竞争的模型。参阅 [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/) 的 Using our services 和 Content 条款。这里不承诺无限制的训练权、排他性、第三方权利转让或向公众另行授予开源许可。若特定用途超出上述范围，须另行核实。可获取文件本身不扩大许可。

**依赖。** 以 CPython 3.12.16 在 Linux x86_64 实测。实际程序只导入标准库与包内代码，未分发解释器或标准库。运行时遵循其[原许可](https://docs.python.org/3/license.html)。补丁复原示例可选使用 shell、cp、patch、diff，不附这些程序，均可直接用工作副本替代。无网络服务或付费依赖。计时只对应所附本地合成负载。

## 逐文件索引

下表同一使用范围适用于对应自制内容和记录。原样保留的环境标识仅用于复现，工具本身的权利属于原权利人。完整性以根目录 SHA256SUMS 为准。

| 文件 | 来源 |
|---|---|
| `BLOCKING.md` | AI 辅助撰写的本题说明、方法或复核记录 |
| `README.md` | AI 辅助撰写的本题说明、方法或复核记录 |
| `RUBRIC.md` | AI 辅助撰写的本题说明、方法或复核记录 |
| `SHA256SUMS` | 清单生成程序按归档前实际字节计算，不含清单本身 |
| `SOURCES.md` | AI 辅助撰写的本题说明、方法或复核记录 |
| `TASK.md` | AI 辅助撰写的本题说明、方法或复核记录 |
| `TRIAL.md` | AI 辅助撰写的本题说明、方法或复核记录 |
| `audit.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `bench.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `calibrate.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `evidence/audit.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/bench.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/bench_results.json` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/bench_trial.json` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/bench_trial.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/calibration.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/commands.txt` | 自编复跑命令清单，含生成日志用的重定向 |
| `evidence/environment.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/frozen.sha256` | 本地实算的文件摘要，核对冻结输入或评测器 |
| `evidence/gate_regression.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/grader.sha256` | 本地实算的文件摘要，核对冻结输入或评测器 |
| `evidence/report.json` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/solution.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/starter.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/trial.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/verify.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `evidence/verify_trial.txt` | 合成工作负载或本地环境的实跑记录，由 Python 标准库及评测程序生成 |
| `reference.patch` | 自产差异文件，由 starter 与对应工作副本逐行生成 |
| `solution/DESIGN.md` | 本题 AI 辅助原创参考工作副本 |
| `solution/planner.py` | 本题 AI 辅助原创参考工作副本 |
| `solution/table.py` | 本题自编起始工程的未修改副本 |
| `solution/test_candidate.py` | 本题 AI 辅助原创参考工作副本 |
| `solution/test_smoke.py` | 本题自编起始工程的未修改副本 |
| `starter/planner.py` | 本题 AI 辅助原创起始模拟器与测试 |
| `starter/table.py` | 本题 AI 辅助原创起始模拟器与测试 |
| `starter/test_smoke.py` | 本题 AI 辅助原创起始模拟器与测试 |
| `tests/__init__.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `tests/cases.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `tests/engine.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `tests/gate_regression.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `tests/margins.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `tests/oracle.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `tests/quality.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
| `trial.patch` | 自产差异文件，由 starter 与对应工作副本逐行生成 |
| `trial/DESIGN.md` | 独立模型试做的实际输出，原样保留，详见 TRIAL.md |
| `trial/planner.py` | 独立模型试做的实际输出，原样保留，详见 TRIAL.md |
| `trial/table.py` | 本题自编起始工程的未修改副本 |
| `trial/test_candidate.py` | 独立模型试做的实际输出，原样保留，详见 TRIAL.md |
| `trial/test_smoke.py` | 本题自编起始工程的未修改副本 |
| `verify.py` | 本题 AI 辅助原创的离线评测、合成输入生成或校准程序 |
