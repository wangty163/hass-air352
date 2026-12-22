# 352 Air - Home Assistant Integration

Home Assistant 自定义集成，支持 [352](https://www.352air.com/) 空气净化器、净水器、加湿器的状态监控和设备控制。

## 支持设备

| 类型 | 传感器 | 控制 |
|------|--------|------|
| 空气净化器 | PM2.5、TVOC、甲醛、CO2、温度、湿度、滤芯寿命 | 电源、运行模式、手动档位、童锁、屏幕、负离子、智能模式 |
| 净水器 | 进水TDS、出水TDS、水温、累计净水量、滤芯寿命 | 童锁 |
| 加湿器（352 H300） | PM2.5、空气质量、温度、湿度、水位、滤芯寿命、PM2.5/湿度阈值 | 电源、童锁、智感模式、待机感应、照明、风干、净离子群、加湿功能、运行模式、手动档位、目标湿度 |

## 已测试设备

- 352 Z120 空气净化器
- 352 H300 加湿净化一体机（已根据实机属性表适配；模式原始值、目标湿度写入等控制细节待实机确认，见下文）

## 安装

需要 Home Assistant 2024.8 或更新版本；现有风扇控制使用了该版本新增的功能标志。

### HACS（推荐）

1. HACS → 集成 → 右上角三点 → 自定义仓库
2. 输入 `https://github.com/wangty163/hass-air352`，类别选 "集成"
3. 搜索 "352 Air" 安装
4. 重启 Home Assistant

### 手动安装

将 `custom_components/air352` 目录复制到 Home Assistant 的 `config/custom_components/` 下，重启 HA。

## 配置

设置 → 设备与服务 → 添加集成 → 搜索 "352 Air" → 输入 352Life App 的手机号和密码。

## 云端故障恢复

启动时如果 352 或阿里云接口暂时超时、不可达，集成会交给 Home Assistant 自动退避重试，
服务恢复后自动加载。运行期间所有设备读取失败会标记为不可用，后续成功读取会恢复状态；
认证错误会进入重新认证流程，临时网关错误不会直接要求重新登录。并发请求共用一次登录，登录失败后等待至少
60 秒再由同一客户端重试，避免多个请求反复登录。

## Z120 控制实体（4.0.0+）

Z120 的控制已拆分为三个职责单一的实体：

| 实体 | 用途 | 可选值 / 行为 |
|------|------|---------------|
| 电源开关 | 仅开机、关机 | 只写入电源属性 |
| 运行模式 | 选择设备模式 | 手动、自动、睡眠、Skin、风干；设备关机时选择会按固件逻辑启动设备 |
| 手动档位 | 选择风量档位 | 1档～6档；选择后会同时把运行模式切换为手动，关机时选择会启动设备 |

这样电源、模式和档位可以分别在 Home Assistant 页面及自动化中控制。352 Z120 固件会在
收到模式或档位命令时启动设备，因此“实体拆分”不代表关机状态下可以预存模式或档位。自动化可分别调用
`switch.turn_on` / `switch.turn_off` 和 `select.select_option`；模式选项为
`manual`、`auto`、`sleep`、`skin`、`air_drying`，档位选项为 `gear_1`～`gear_6`。

旧的空气净化器 `fan` 实体仍保留用于兼容已有自动化，但对 Z120 默认禁用。升级前已经注册并启用的
`fan` 实体可能继续保持启用状态；确认页面和自动化都已改用上述三个实体后，可在实体设置中手动禁用它。
若暂时需要回退，重新启用旧 `fan` 实体即可。

## 352 H300 加湿净化一体机（5.2.0+）

H300 的 `categoryKey` 为 `humidifier`，产品键为 `a1Jref2ui7k`。集成根据实机属性表
为其创建空气净化与加湿相关实体，且不会向 H300 发送 Z120 专用的
`ResearchAllProperty` / `SetResearchAll` 查询或 9 属性复合设置帧。

- 传感器：PM2.5、空气质量、实际风量、温度、湿度、水位、PM2.5/湿度上下限、
  两路滤芯寿命/剩余寿命/总寿命/真伪、硬件固件版本、设备模式等；累计运行时间、
  开机加湿设置、联动状态作为诊断实体（后两项默认禁用）。
- 开关：电源、童锁、智感模式、待机感应、照明、风干、净离子群、加湿功能；每次只写入
  对应的单个属性。
- 运行模式与手动档位：模式选项为 `manual`、`auto`、`sleep`、`skin`，档位为
  `gear_1`～`gear_5`；选择档位会同时写入 `WindSpeed` 和 `WorkMode`。
- 目标湿度：`number` 实体，范围 40%～70%，步长 1%，写入 `targetHumidity`；
  设备上报的 `0.0` 视为未设置，显示为未知。

以下 H300 语义依据实机快照和公开资料推断，仍待实机控制确认：

- `WorkMode` 原始值按 `auto=1`、`sleep=2`、`skin=3`、`manual=4` 解析
  （`auto=1` 与实机快照一致，其余沿用 Z120 的顺序）。
- `targetHumidity` 可写范围与步长按 40%～70%、1% 处理。
- `illumination` 在物理面板上可能有屏幕/水箱/全关多种状态，当前作为 0/1 开关暴露。
- `totalRunTime`、`PoweronHumidification`、`LinkageStatus` 的单位和业务含义尚未确认，
  因此仅作为诊断只读实体。

H300 暂无主动全量查询属性；运行状态依赖 10 秒云端快照对账和官方 App 账号 MQTT 推送。

## Z120 传感器主动刷新（5.1.0+）

Z120 的 `/thing/properties/get` 只返回云端已有快照，不会要求设备重新采样。5.1.0 开始，
集成每 60 秒先发送官方 App 使用的 `ResearchAllProperty` 全量查询属性，等待设备上报后再读取
快照。因此即使净化器处于关机监测状态、官方 App 没有打开，PM2.5、PM10、TVOC、甲醛、
温度和湿度等运行属性也会持续刷新。查询命令失败时自动退回原有云端快照，不影响实体控制。

开发验证：

```bash
python3 -m unittest discover -s tests -v
# 下面两项需在安装了 Home Assistant 的 Python 环境中执行
PYTHONPATH=. python3 tests/verify_real_ha_contract.py -v
python3 -m pip install -r requirements-test.txt
python3 -m pytest -q tests/verify_recovery.py tests/verify_options_flow.py tests/verify_z120_settings.py
```

## Z120 设置开关与可选 User-Agent

Z120 的待机感应（`StandbySensorSwitch`）、智能模式（`SmartModeSwitch`）和微波感应
（`MicrowaveSensor`）在官方面板中以 9 个设置属性（上述三个开关及 PM2.5、甲醛、TVOC 的开机/关机阈值）
组成的完整帧写入。集成在每次切换前先发送官方 `SetResearchAll` 查询，再读取云端返回的全部设置；
本次读取缺少任一设置或数值无效时拒绝写入并报错，不会用旧缓存或默认值代替。尚未被设备确认的上一条切换命令会保留在下一帧中，
避免连续切换时互相覆盖。开启智能模式会同时开启待机感应，与官方面板一致。其他型号只写入单个属性，不发送 Z120 专用查询。

添加集成时或在集成“选项”中可填写可选的 User-Agent，用于 `app.352air.com` 请求；留空或清空后不发送自定义 User-Agent。

## 工作原理

1. 通过 352 API 登录获取 access_token
2. 通过阿里云 IoT 生活物联网平台（飞燕）认证获取 iotToken
3. 通过阿里云 IoT API Gateway 获取设备列表和初始属性
4. Z120 每 60 秒发送一次官方 `ResearchAllProperty` 全量查询，主动要求设备上报运行属性
5. 建立官方 App 同款账号 MQTT 长连接，接收属性、在线状态和事件推送
6. 通过 `/thing/properties/set` 下发控制；HA 立即显示目标值，约 0.4～0.6 秒后由设备推送确认
7. 保留 10 秒 REST 轮询作为断线和漏消息时的安全对账，并按属性时间戳拒绝旧快照回滚状态

## 依赖

使用 Home Assistant 内置的 `aiohttp`，以及 `paho-mqtt==2.1.0` 维护官方账号长连接。

## License

MIT
