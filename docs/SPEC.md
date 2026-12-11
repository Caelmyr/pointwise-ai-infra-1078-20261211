# 工位协议

CLI 的 `call <command> --file <path>` 和 `POST /v1/<command>` 接受相同的 JSON 对象。CLI 可用 `--file -` 读标准输入，也可用 `--json` 直接给对象。回执通过标准输出或 HTTP 返回。输入错误返回 JSON `error`，HTTP 常用 400、404 和 409。任何 JSON 对象字段都只能出现一次。

## 夹具与参考件

| 操作 | 请求要点 |
| --- | --- |
| `register-fixture` | `bench`、`revision` 及 `groups`。每组的 `group` 与 `jaw` 在卡内唯一，指定 `min_pairs`、可选 `accept_bps` 和 `margin`。 |
| `setup` / `clearance-card` | `bench` 和 `revision`。返回待准备的参考组或各夹具的放行余量。 |
| `fixture-diff` / `changeover` | `bench`、`before` 及 `after`。返回卡片变动或机械换夹动作。 |
| `open-capture` | `capture`、`bench` 及 `revision`。以后续读取所用的夹具卡绑定这次采集。 |
| `ingest-reference` | `capture` 及 `reports`。每条包括 `report`、`impact`、`piece`、`group`、`round`、`score`。 |
| `freeze-capture` / `capture` | `capture`。返回这批记录的状态、数量及封存指纹。 |
| `reference-trace` | `capture` 和 `piece`。按轮组织源报告。 |
| `verify-capture` | `capture`。复核封存指纹以及对应的夹具卡。 |
| `capture-worklist` | `capture`。列出缺第一轮或第二轮的件，以及最少追加件数。 |
| `diagnose` | `diagnosis` 和已封存的 `capture`。给出分组单读资格、描述和诊断指纹。 |
| `review-sheet` / `diagnosis` | `diagnosis`。工作台列表按夹具查看资格，原诊断可独立读取。 |

`score` 是整数余量。`round` 是 1 或 2。`report` 是数据采集器的报告编号。`impact` 来自机台的物理冲程序号。一个参考件在单份采集中绑定一个 `group`。多条报告可指向同一个物理冲程，参考台的原始联动需可追溯。

### 单读资格的随动度量

诊断按夹具修订、组、实物和冲程来源判定。一件只有在两轮各有一枚可信且互不相同的物理冲程时才形成一个有效对：镜像到同一 `impact` 的多份报告只算一枚；缺轮、同一轮出现无法确定取舍的多枚冲程、或两轮共用同一冲程的件被排除并记入 `excluded_pieces`。达到卡片 `min_pairs` 的有效对才参与判定。

随动强度取同件两轮读数的皮尔逊相关系数，按基点输出为 `tracking_bps`，完全同向为 `10000`、完全反向为 `-10000`。每轮按各自零点和跨度中心化，更换任一轮的共同零点或按正刻度缩放都不改变结论。读数没有变化（任一轮方差为零）时无法建立随动，记为 `no_reading_variation`。阈值用卡片的 `accept_bps` 做精确整数比较，不在比较前把度量粗舍入；`eligible` 要求有效对数达标且强度达到阈值。诊断仍绑定原封存批次和夹具卡指纹。

## 压件与出仓

| 操作 | 请求要点 |
| --- | --- |
| `arm-tray` | `tray`、`diagnosis`、`mode`（`single` 或 `pair`）、整数 `capacity` 及 `pieces` 数组。每件写 `piece` 和 `group`。 |
| `auto-arm-tray` | `tray`、`diagnosis`、整数 `capacity` 及装盘顺序 `pieces`（不含 `mode`）。按整盘决定一次配方、装入即固定，并返回选择理由。 |
| `tray` / `tray-forecast` / `tray-instructions` | `tray`。分别读进度、预算能覆盖的工件和待压件明细。 |
| `strike` | `tray`、`piece` 和 `reports`，每条含 `report`、`impact` 和 `score`。 |
| `fixture-sweep` | `tray`。按盘内实际顺序列出所需换夹操作。 |
| `receipt` / `stroke-trace` | 读取指定 `tray`、`piece` 的收据，或仅给 `tray` 查看盘内冲程表。 |
| `handoff` | `tray`、`piece`、`ticket` 和 `dock`。对有放行收据的工件生成实际仓单。 |
| `dock-queue` / `reconcile-tray` | `tray`。查询待提货、已交接或需继续处理的工件。 |
| `pickup-slip` | `tray`。列出未提货放行件的位置和收据编号。 |
| `dock-manifest` / `verify-manifest` | `dock`。读取出仓单或验证出仓单与压件记录的一致性。 |
| `ticket` / `verify-ticket` | `ticket`。读取一张仓单或检查它绑定的压件收据。 |

`auto-arm-tray` 的策略：装盘工件所属分组全部持有单读资格时选 `single`（每件 1 次冲程，当班最省）；只要有一个分组仍被诊断留置单读，整盘改用 `pair`（每件 2 次冲程）。配方随托盘保存，之后只能用这一种，不能重排或越件补测；重复提交同一 `tray` 回放已装入的配方。

`strike` 以物理 `impact` 计冲程：指向同一 `impact` 的多份 `report` 是同一冲程的镜像，只计一次，但该冲程的 `score` 必须一致，来源（同 `report` 改报）或分数冲突一律拒绝。双读台仅给镜像而缺第二次真冲程时返回 `awaiting`，不动额度和当前盘位，仓口拿不到可交接件；补齐独立冲程后按完整证据重送，双读按两次余量的均值口径（即余量和对 2 倍下限）判定。已用冲程不能重新归给另一件。`awaiting` 表示本次没有结束当前件。补齐时重送该件的完整报告。完整件的状态为 `released`、`held` 或 `deferred`。同一盘在运行中顺序固定。只有 `released` 可获得仓单，仓单可在独立进程读取。
