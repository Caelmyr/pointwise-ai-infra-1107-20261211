# FiberBath 纤维见证条工作台

登记调湿印标的巡验网格、模型记录和外部检验单。值班台安装一只方向匣，查询目标范围，从设备记录领出有寄交标签的真值条，由收件台签收。

## 本机测试和诊断

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
python3 -m fiberbath demo
python3 -m fiberbath bench --rows 14000
python3 -m fiberbath fuzz --trials 120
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
