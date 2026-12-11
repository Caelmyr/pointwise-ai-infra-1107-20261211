# 操作与运送契约

`/lots` 收 `id,gauge,reference,grid,low,high,runup,uses`。网格升序，湿度均为实际整数格。每项用途包括 `id,goal,office,medium`。尖括号表示已登记的记录名。

| 操作（在 `/lots/<lot>` 下） | 请求字段 | 结果 |
| --- | --- | --- |
| `POST /sweep` | `id,reference,gauge,readings` | 同轮同方向同湿度的实测、预测单条归档 |
| `POST /compare/<sweep>` | `other` | 两份证据在各湿度点的边际比较 |
| `GET /cycles/<sweep>` | 无 | 哪些物理周期在两支都有完整网格，缺点名单 |
| `GET /loop/<sweep>` | 无 | 每周期升湿减降湿残差环差的约分精确分数、缺点、完整周期数与等权精确均值、开方向班许可 |
| `POST /certificate` | `id,sweep,reader,difference,serial` | 具名的独立检验单及有理数结果（外部附件手工路径，保留） |
| `POST /install` | `id,certificate,cartridge,direction,operator` | 凭外部检验单实装匣、设备范围与内容摘要 |
| `POST /open` | `id,sweep,cartridge,direction,operator` | 从已登记巡验直接开方向班；许可规则通过后才封班，开班记录绑定巡验原件指纹（含原预测）、环差报告与实装匣指纹；不合格返回 400 且不占班位 |
| `GET /envelope/<shift>` | 无 | 实装匣的额定物理窗口、从基床的距离与能规划的用途 |
| `GET /board/<shift>` | 无 | 本班各用途的实领/签收状态、未领原因（基床行程不足等）与两个保管台的取舍汇总 |
| `POST /record/<shift>` | `id,job,subject,gauge,cartridge_digest,frames` | 仪器真实记录独立存档（证据不合格也保留原记录） |
| `POST /supplement/<trace>` | `id,frames`（可选 `trace` 须与路径一致） | 进程重开后补传原轨迹首末之间漏到的缓存帧；沿用同班、实物、用途、仪表、匣与采时刻度；不得同刻替换已有读数 |
| `GET /supplements/<trace>` | 无 | 原轨迹、全部补件、按刻合并帧与当前行程/稳湿资格判定 |
| `POST /dispatch/<shift>` | `id,office,trace` | 领条；合并原轨迹与补件后校验末段定向行程（沿实装方向≥`runup` 格）与终点连续稳湿 `4` 拍（相邻目标样本间隔≤`2` 拍且覆盖到末帧），并发情况下同一件实物只能签出一次 |
| `POST /verify/<ticket>` | `office,digest,inspector` | 接收核签 |
| `GET /label.txt/<ticket>` | 无 | 随实物的文字标签（用途、终值、末段方向距离、稳湿区间、匣/实物、实际引用记录） |
| `GET /deliveries.csv` | 无 | 同一数据库快照内的寄交、签收状态 |

方向值 `rising` 表示吸湿，`falling` 表示脱湿。每个见证条在已装匣的基床独立预平衡。仪器按既有真实采样顺序上传帧，字段 `tick,humidity,optical`。`tick` 必须严格递增，湿度记录可以持平或反弹。设备轨迹保存在历史中，交给收件台的标签会保留领用终点和指纹。

残差为 `optical - estimate`。对每个物理周期，把升湿支与降湿支在实际网格坐标上的残差分别连成分段直线，环差为两支折线间有符号面积（升湿减降湿，梯形法，含非匀格宽）除以网格总宽 `grid[-1]-grid[0]`，结果以约分有理数报告；各完整周期等权取精确均值。两支未在同一周期覆盖全部网格点时该周期不补点、不进入统计。开方向班的实装许可为：完整周期至少 `2` 个、各完整周期环差同号且非零、精确均值绝对值至少 `3`。`examples/calm.json` 环差每周期 `0/1`、均值 `0/1`，不能开；`examples/loop.json` 每周期 `4/1`、均值 `4/1`，可以开（符号指向 `rising`）；`examples/weighted.json` 非匀格宽下每周期 `7/3`、均值 `7/3`，仅用于复验几何且不达阈值。

每张领条另须通过两道实物证据门：末段定向行程（方向反转即重置方向与距离，原位持平不重置）沿实装方向累计至少 `runup` 格；终点连续稳湿 `4` 拍——仅当相邻实采样本都在目标湿度且拍间隔至多 `2` 时该段时间才有证据覆盖，覆盖链必须连续到最后一帧。证据断开时 `dispatch` 返回 400 且不产生领条，但原轨迹保留。进程重开后可用 `POST /supplement/<trace>` 补传原轨迹首末之间的缓存帧（沿用同一班、实物、用途、仪表、匣与采时刻度，不得同刻替换）；补件与原轨迹按拍合并后重新过门，原未领调湿即可就原实物领条。另起一轮的新轨迹不能作为原轨迹补证。

来源与牌号经独立校验。`trace-span`、`photos`、`motion`、`sample-clock` 给验机人员不同的原轨迹查阅视图。`history` 支持输入 `after,limit`，库存和回执都可从重开的同一数据库查看。只读操作不消耗记录代次。

HTTP 中 `GET` 查询、`POST` 导入或执行。新记录 201；格式或业务条件错误 400；未知记录 404；重复冻结 409。CLI 支持对应同名动作、批号、按需记录名及 JSON 文件。用 `-` 读标准输入，`routes` 报出动作列表，`relay` 可从 CLI 调用真实本地 HTTP 站。
