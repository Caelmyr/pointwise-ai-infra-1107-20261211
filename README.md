# FiberBath 纤维见证条工作台

登记调湿印标的巡验网格、模型记录和外部检验单。值班台安装一只方向匣，查询目标范围，从设备记录领出有寄交标签的真值条，由收件台签收。

## 本机测试和诊断

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
python3 -m fiberbath demo
python3 -m fiberbath scenario
bash scripts/rehearse.sh
python3 -m fiberbath bench --rows 14000
python3 -m fiberbath fuzz --trials 120
```

`scenario` 用临时台账跑完整叙事并自检：三份巡验的精确环差、`calm` 被拒且不占班位、`loop` 直接开吸湿班、主班把 `label-damp`/`label-control` 实交到 `damp-desk`/`lab` 并核签、`label-dry` 因距干基床仅 `2` 格（末段须走足 `3` 格）等下一个脱湿班；独立工位上 `[0,1,2,8]` 拍/`[0,3,5,5]` 格的验机条因 `2→8` 拍证据断开被拒并保留原记录，冷重开补回 `4、6` 拍的 `5` 格后就原轨迹、原实物领条。`scripts/rehearse.sh` 用多个真实 CLI 进程和 `state/` 下持久台账复跑同一流程。

环差复验（先 `python3 -m fiberbath register examples/lot.json` 并 `sweep pellicle examples/<name>.json`）：

```sh
python3 -m fiberbath loop pellicle calm      # 每周期 [0,1]，均值 [0,1]，eligible=false
python3 -m fiberbath loop pellicle loop      # 每周期 [4,1]，面积 [24,1]，均值 [4,1]，eligible=true
python3 -m fiberbath loop pellicle weighted  # 非匀格宽 1/3/2：面积 [14,1]，环差 [7,3]，均值 [7,3]
```

直接从合格巡验开方向班（外部检验单的 `certificate` + `install` 手工路径仍然保留）：

```sh
printf '{"id":"rise-class","sweep":"loop","cartridge":"cartridge-rise-01","direction":"rising","operator":"duty-officer"}' \
  > /tmp/open.json
python3 -m fiberbath open pellicle /tmp/open.json
python3 -m fiberbath board pellicle rise-class
```

补传漏到缓存的帧（路径键是原轨迹 id，补件只允许原首末之间的新拍）：

```sh
printf '{"id":"cache-4-6","frames":[{"tick":4,"humidity":5,"optical":15},{"tick":6,"humidity":5,"optical":15}]}' \
  > /tmp/cache.json
python3 -m fiberbath supplement pellicle ctrl-raw /tmp/cache.json
python3 -m fiberbath supplements pellicle ctrl-raw
```

Python 3.11，零外部软件包。`demo` 做真实登记、外部检验登记、装匣、采样、发条和核签，使用自己的临时数据库。`bench` 测模型巡验和边际汇总。

## 登记与查阅

```sh
python3 -m fiberbath register examples/lot.json
python3 -m fiberbath sweep pellicle examples/calm.json
python3 -m fiberbath sweep pellicle examples/loop.json
printf '{"other":"loop"}\n' | python3 -m fiberbath compare pellicle calm -
python3 -m fiberbath cycles pellicle loop
python3 -m fiberbath routes
python3 -m fiberbath serve --port 22622
```

可用 `--journal` 指定其他 SQLite 台账。HTTP 由同一程序服务。支持读 `GET /healthz`、`GET /lots`、`GET /lots/pellicle/marginals/loop`。在另一个终端可运行 `python3 -m fiberbath check-station http://127.0.0.1:22622`。

- [操作与运送契约](docs/SPEC.md)
- [结构与存储边界](docs/DESIGN.md)

## Docker Compose（可选）

```sh
docker compose up --build
```

`app` 在 `127.0.0.1:22622` 提供同一 API，台账保存在容器卷。
