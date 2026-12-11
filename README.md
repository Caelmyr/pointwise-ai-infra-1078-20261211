# KeyBench 触键组件校验台

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m keybench demo
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m keybench bench --size 256
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m keybench fuzz --seed 17 --rounds 30
```

需要 Python 3.11，全部功能使用标准库。`demo` 在独立的临时台面完成登记、复测、压件和签发。`bench` 按固定托盘大小测量处理速率，报告实测 P95 和 Python 跟踪内存。`fuzz` 重排台面上传并加入原报告重发，再比较冻结采集和诊断输出的一致性。

## 在真实数据库中操作

```sh
export PYTHONPATH=src
python3 -B -m keybench --db cell.sqlite3 call register-fixture --file samples/fixture.json
python3 -B -m keybench --db cell.sqlite3 call open-capture --json '{"capture":"controls-A","bench":"bench-A","revision":"r1"}'
python3 -B -m keybench --db cell.sqlite3 call ingest-reference --file samples/reference.json
python3 -B -m keybench --db cell.sqlite3 call freeze-capture --json '{"capture":"controls-A"}'
python3 -B -m keybench --db cell.sqlite3 call diagnose --json '{"diagnosis":"observed-A","capture":"controls-A"}'
python3 -B -m keybench --db cell.sqlite3 call arm-tray --file samples/tray.json
python3 -B -m keybench --db cell.sqlite3 call auto-arm-tray --file samples/auto-tray.json
python3 -B -m keybench --db cell.sqlite3 call strike --file samples/strike.json
python3 -B -m keybench --db cell.sqlite3 call handoff --json '{"tray":"load-A","piece":"cap-A","ticket":"load-A-1","dock":"west"}'
python3 -B -m keybench --db cell.sqlite3 call dock-manifest --json '{"dock":"west"}'
```

在另一个终端运行 `python3 -B -m keybench --db cell.sqlite3 serve` 可从 HTTP 读取同一工作台。访问 `GET /healthz` 确认进程可用，`GET /routes` 查询命令清单。业务命令以 JSON 对象请求发送到 `POST /v1/<command>`。

字段及状态见 `docs/SPEC.md`。工位之间的职责、存储及版本规则见 `docs/DESIGN.md`。

## 容器部署

已有 Python 基础镜像时可用 `docker compose up --build`。服务绑定宿主机回环端口 22200，工作数据库存于 `press-state` 卷。
