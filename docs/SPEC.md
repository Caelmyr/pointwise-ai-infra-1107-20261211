# 操作与运送契约

`/lots` 收 `id,gauge,reference,grid,low,high,runup,uses`。网格升序，湿度均为实际整数格。每项用途包括 `id,goal,office,medium`。尖括号表示已登记的记录名。

| 操作（在 `/lots/<lot>` 下） | 请求字段 | 结果 |
| --- | --- | --- |
| `POST /sweep` | `id,reference,gauge,readings` | 同轮同方向同湿度的实测、预测单条归档 |
| `POST /compare/<sweep>` | `other` | 两份证据在各湿度点的边际比较 |
| `GET /cycles/<sweep>` | 无 | 哪些物理周期在两支都有完整网格，缺点名单 |
| `POST /certificate` | `id,sweep,reader,difference,serial` | 具名的独立检验单及有理数结果 |
| `POST /install` | `id,certificate,cartridge,direction,operator` | 实装匣、设备范围与内容摘要 |
| `GET /envelope/<shift>` | 无 | 实装匣的额定物理窗口、从基床的距离与能规划的用途 |
| `POST /record/<shift>` | `id,job,subject,gauge,cartridge_digest,frames` | 仪器真实记录独立存档 |
| `POST /dispatch/<shift>` | `id,office,trace` | 领条，并发情况下同一件实物只能签出一次 |
| `POST /verify/<ticket>` | `office,digest,inspector` | 接收核签 |
| `GET /label.txt/<ticket>` | 无 | 随实物的文字标签 |
| `GET /deliveries.csv` | 无 | 同一数据库快照内的寄交、签收状态 |

方向值 `rising` 表示吸湿，`falling` 表示脱湿。每个见证条在已装匣的基床独立预平衡。仪器按既有真实采样顺序上传帧，字段 `tick,humidity,optical`。`tick` 必须严格递增，湿度记录可以持平或反弹。设备轨迹保存在历史中，交给收件台的标签会保留领用终点和指纹。

来源与牌号经独立校验。`trace-span`、`photos`、`motion`、`sample-clock` 给验机人员不同的原轨迹查阅视图。`history` 支持输入 `after,limit`，库存和回执都可从重开的同一数据库查看。只读操作不消耗记录代次。

HTTP 中 `GET` 查询、`POST` 导入或执行。新记录 201；格式或业务条件错误 400；未知记录 404；重复冻结 409。CLI 支持对应同名动作、批号、按需记录名及 JSON 文件。用 `-` 读标准输入，`routes` 报出动作列表，`relay` 可从 CLI 调用真实本地 HTTP 站。
