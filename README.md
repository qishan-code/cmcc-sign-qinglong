# 中国移动 / 中国联通 自动签到与活动自动化

一套基于抓包分析的中国移动 App 活动自动化脚本，覆盖签到领流量/话费、周三充值日拼图、评价有礼、限时秒杀、话费余额查询等日常活动。首次抓包获取 `app_token`；会话模板里的 `t`（一键登录票据）约 30 天到期，到期或 App 重新登录后需重抓一次（见「获取凭证」「自动恢复」）；支持多账号、消息推送、定时任务。另附完整中国联通每日常驻任务 `unicom/unicom_daily.py`（主签到 + `chinaUnicom.py` 10 个活动模块 + cu-tools 3 个扩展，使用独立的 `unicom_ck` 抓包授权）。

## 功能一览

| 脚本 | 功能 | 频率建议 |
|------|------|----------|
| `cmcc_sign.py` | 每日签到、自动领取累计/连签奖励、AI豆任务、拓展活动、周三充值日 | 每天 1 次 |
| `cmcc_wed.py` | 周三充值日：每日任务 + 抽拼图 + 集齐自动领券 + 场次秒杀 | 每天 1 次（秒杀仅周三） |
| `cmcc_rate.py` | 评价有礼：每周满分评价得评价币，攒够自动兑换话费/流量券 | 每周 1 次 |
| `cmcc_seed.py` | AI豆苗养成记：签到、浏览/直播/分享任务、领取阳光值 | 每天 1 次 |
| `cmcc_gold.py` | 签到专属AI豆兑换话费券（5元→2元→1.5元→1元 顶格兑） | 每天 1 次 |
| `cmcc_seckill.py` | 假期限时秒杀（如 5 元话费加赠券） | 仅活动期 |
| `cmcc_fee.py` | 话费余额查询并推送（会话仅 ~180 秒，须抓完立刻跑，不能进定时任务） | 手动 |
| `cmcc_flow.py` + `flow.js` | 流量余量 → iPhone 桌面 Widget（每 15 分钟自动刷新；`t` 有效期内无需再抓包） | Mac 常驻每 15 分钟 |
| `cmcc_yunpan.py` | 中国移动云盘（云朵中心）AI豆签到、任务、记录豆领取、备份/通知任务及活动巡检；使用独立的 `ydyp_*` 环境变量授权 | 每天 4 次（8/10/12/15 点） |
| `unicom/unicom_daily.py` | 中国联通全任务入口：主签到/任务中心/月签有礼/话费红包（`unicom_signin.js`）+ `chinaUnicom.py` 10 个活动模块 + cu-tools 3 个扩展（通通乡村/福利商城九宫格/好运开转）；使用独立的 `unicom_ck` 抓包授权 | 每天 1 次 |
| `liaoning/liaoning.py` | [辽宁移动专属活动](docs/liaoning.md)（充值先领券抽奖） | 辽宁号码每天 1 次 |

分省/分活动的详细说明归档在 [docs/](docs/) 目录（如 [辽宁移动活动](docs/liaoning.md)）。

除 `cmcc_yunpan.py`、`unicom/` 联通任务使用各自独立的环境变量授权外，其余脚本共用一份 `config.json`；所有脚本互不影响，每步结果都可通过 Server酱/Bark 推送到手机。

## 快速开始

```bash
pip3 install -r requirements.txt        # 最低安装：pip3 install requests
cp config.example.json config.json      # 填入凭证（见下一节）
python3 cmcc_sign.py                    # 首次运行
python3 cmcc_sign.py --dry-run          # 或先只查状态，不做任何操作
```

运行后按手机尾号生成凭证缓存文件 `.cmcc_jwt_cache_<尾号>.json`；多账号复制多份 config 并用 `--config` 区分。（jwt 已不能单独续期，凭证有效期取决于 `app_token`，见「获取凭证」。）

## 获取凭证

1. 手机装抓包工具（Proxyman / Charles / Stream 等），对 App 开启 HTTPS 抓包；
2. 打开中国移动 App → 我的 → 签到领流量，进入签到页；
3. 在抓包记录中找到 `wx.10086.cn/qwhdsso/appTokenLogin` 这条 POST 请求；
4. 复制请求体里 `token` 字段的完整值填入 `config.json` 的 `app_token`（形如 `JSESSIONID=xxx; UID=xxx; ...; ticketID=NingBo`，尾部属性标记可留可删）；
5. 同一请求体里的 `provinceCode`、`cityCode` 一并照抄。

![appToken 抓包位置示例](images/app-token-capture.png)

脚本会自动用 `app_token` 登录并续签一个长期凭证（jwt），每次运行优先用 jwt 续期，失败后回落 `app_token`。

> **2026-10-22 实测：jwt 免票据续期已失效。** 服务端新签发的 jwt 下一次单独续期即返回
> `APP登录状态已过期`；SSO 登录页已下发 `enableJwtLogin=false`、`POST /qwhdsso/jwtLogin`
> 返回「当前接口不可用」；`jwt + JSESSIONID cookie` 同样失败。**`app_token` 因此是唯一有效
> 凭证**。脚本仍先试 jwt（服务端若恢复即自动生效），每次多打一条「jwt 续期失败」日志属预期现象；
> `app_token` 自身过期时由 `cmcc_session.py` 自动现签新会话恢复（见「自动恢复」）。

`app_token` 绑定 App 原生登录会话，App 内**退出登录、切换账号或重新登录**都会使其立即失效。
不过其中的 JSESSIONID 会话**闲置约 1~3.5 小时还会被服务端回收**，报「APP登录状态已过期」——
但这已由 `cmcc_session.py` 自动解决（见下节），**不需要人工重抓，也不需要常驻保活**（例外见下：模板 `t` 到期后必须重抓）。
凭证属于账号敏感信息，只在本地使用，切勿外传。

### 自动恢复（`cmcc_session.py`）

**根因**：`appTokenLogin` 会校验 JSESSIONID 会话，闲置即被回收；而冷启动的
`client.app.coc.10086.cn` / `POST /biz-orange/LN/uamonekeylogin/autoLogin`
**根本不校验会话**——实测随机 UUID、空值都能返回 `000000` 并换发全新活会话，
它靠请求体里的 `cellNum`（RSA 加密手机号）识别用户。

因此正确做法不是保活，而是**每次运行时现签一张新会话**。`cmcc_sign.exchange_session()`
在 `appTokenLogin` 收到过期错误时，会自动调 `autoLogin` 现签后重试一次，全自动、无需常驻进程。

**限频（重要）**：`autoLogin` 本质就是一次「App 一键登录」，调多了会被行为风控——先是
`214100`（请求疑似存在风险），再是 `214103`（登录过于频繁，**需人脸识别解封，手机 App 会一起被封**）。
流量 Widget 每 15 分钟刷新一次，早期版本每次都现签，一天几十次登录，正是封控诱因。现在：

- 现签结果落盘 `.cmcc_mint_<尾号>.json`，**跨进程复用 8 小时**（`MINT_TTL`），Widget 一天只登录 2~3 次；
- 两次现签至少间隔 10 分钟（`MINT_MIN_INTERVAL`），多脚本同时跑不会抢签；
- 命中 `233031`/`214100`/`214103`/`213245` 后分别静默 10 分钟/2 小时/24 小时/2 小时（`RISK_SILENCE`），
  期间所有脚本直接跳过登录（Widget 保留上一份数据）——继续重试只会延长封控；
- `213245`（「该手机号码登录已过期」）不是风控，是模板里的一键登录票据 `t` 过期（约 30 天）或被 App 重新登录顶掉：
  此时**只在 App 内重登没用**，必须重抓一次 `uamonekeylogin` 并用 `--har` 导入模板，再清掉
  `.cmcc_mint_<尾号>.json` 里的 `blocked_until`/`blocked_code` 才能恢复；
- 一轮脚本里登录一旦判定失败，后续活动不再重复登录；业务接口回 `410000`/`210000`
  （会话回收/顶号）时清缓存，下次再现签。

**已被封控时**：删掉 `.cmcc_mint_<尾号>.json` 不会解封，先在 App 内完成人脸识别/验证，
并暂停定时任务至少一天，再恢复运行。

**抓包用于取出签名模板（`xk` + `cellNum` + `t` 等），但不是一劳永逸**：`t` 是一键登录票据，约 30 天到期，或在 App 内重新登录后即作废，届时需重抓一次：

```bash
python3 cmcc_session.py --har ~/Desktop/xxx.har   # 存 profile（`t` 到期后需重抓）
python3 cmcc_session.py --print-template          # 打印模板，供 CI 用
python3 cmcc_session.py --refresh                 # 手动现签一张（调试用）
python3 cmcc_session.py --show                    # 查看当前会话剩余有效期
python3 cmcc_session.py --self-test               # 离线自检（无需抓包）
```

抓包要求：Proxyman 过滤 `uamonekeylogin`，App **冷启动**一次（先杀掉进程再打开）。若刚在 App 内重新登录，**重登后要立刻重抓**，旧模板里的 `t` 已随重登作废。
profile 按手机尾号存为 `.cmcc_session_<尾号>.json`（含凭证，已被 `.gitignore` 覆盖）。

**GitHub Actions 用法**：把 `--print-template` 的输出存进 Secret `CMCC_SESSION_TEMPLATE`
即可，无需本地 profile（脚本会自动从环境变量读模板）。因 Actions 的 `*/5` cron 实测常延迟
2 小时以上、无法当保活，而现签方案本就无需保活，两者正好契合。

加密体系（2026-10-26 抓包实测，均与真实抓包逐字节对齐）：

| 项 | 算法 |
|----|------|
| 请求体 | `AES-128-CBC(key=tVkdaRWRY0ZkV1Vr, iv=VjFSQ1ZtVkQxRTlQ)` + PKCS7 → base64 |
| 响应体 | base64 → `AES-128-CBC(key=RYV0hCV1lV25KYVJ, iv=VjFSQ1ZtVkQxRTlQ)` |
| `x-token` | base64(AES-CBC(`bAIgvwAuA4tbDr9d`/`9791027341711819`)(`xk_path_x-time_x-nonce`)) |
| `xs` | `md5(url + "_" + 明文JSON + "_Leadeon/SecurityOrganization")` |
| `x-sign` | `md5(x-token + "_" + x-time + "_" + x-nonce + "_" + 当前JSESSIONID值)` |

要点：网关强校验 `x-qen`/`xs`/`xk`/`cv`（任一错误即 403）；`Cookie` 头必须存在（缺则
`950102 x-sign错误`），但值随意；明文里的 `xk`、`t` 与 `reqBody.cellNum`
必须沿用抓包值（`xk`/`cellNum` 由 App 内自研 RSA 生成、无法伪造；`t` 是一键登录票据，约 30 天过期）。`retCode=233031` 为同号短时间
多次现签被限流（约 1 分钟窗口），`214100`/`214103` 为升级后的行为风控（脚本会按
`RISK_SILENCE` 自动静默）；`client.app.coc.10086.cn` 需
`OP_LEGACY_SERVER_CONNECT`，只设 `SECLEVEL=1` 会握手失败。

## 配置说明

`config.json` 各字段（均可被同名环境变量覆盖，适合 CI）：

| 字段 | 说明 | 默认 |
|------|------|------|
| `app_token` | App 票据，抓包获取（环境变量 `CMCC_APP_TOKEN`） | 必填 |
| `phone` | 手机号（`CMCC_PHONE`） | 必填 |
| `coc3_ticket` | AI豆苗养成记凭证；**通常无需配置**，脚本会用 `cmcc_session.py` 自动现签。手工指定时填 `client.app.coc.10086.cn` 请求的整串 `cookie` 头（`CMCC_COC3_TICKET`） | 选填 |
| `province_code` / `city_code` | 省/市编码（`CMCC_PROVINCE_CODE` / `CMCC_CITY_CODE`） | 731 / 0731 |
| `fee_session_cookie` | 话费查询用会话，见 `cmcc_fee.py` 一节（`CMCC_FEE_SESSION`） | 选填 |
| `serverchan_sendkey` | Server酱推送（`CMCC_SERVERCHAN_SENDKEY`） | 选填 |
| `bark_url` | Bark 推送，形如 `https://api.day.app/你的key`（`CMCC_BARK_URL`） | 选填 |
| `activity_id` / `channel_id` / `carrier_operator` / `app_version_code` | 活动参数，照抄模板即可 | 已填好 |

多账号：复制 `config.json` 为 `config2.json` 填入另一号码，运行时加 `--config config2.json`。凭证缓存按尾号自动隔离，不会串号。

版本 tag：config 结构变更打 patch 版（v1.0.x），新增活动脚本打 minor 版（v1.x.0），均为附注 tag 并随提交推送。

## 每日主脚本 `cmcc_sign.py`

默认运行做两件事：**每日签到** 和 **自动领取累计/连签奖励**。AI豆任务、拓展活动、AI豆苗养成记、周三充值日通过参数选择，可任意组合：

```bash
python3 cmcc_sign.py                          # 签到 + 领取累计/连签奖励
python3 cmcc_sign.py --tasks --games --seed --wed    # 再加上全部顺带活动

# 按需单独叠加
python3 cmcc_sign.py --tasks                  # 加做 AI豆任务
python3 cmcc_sign.py --games                  # 加做拓展活动
python3 cmcc_sign.py --seed                   # 加做 AI豆苗养成记
python3 cmcc_sign.py --wed                    # 加做周三充值日

# 其他选项
python3 cmcc_sign.py --dry-run                # 只查状态，零操作
python3 cmcc_sign.py --no-claim               # 只签到，不领奖励
python3 cmcc_sign.py --delay 1800             # 启动前随机延迟 0~1800 秒（防风控，定时任务建议加）
```

各部分说明：

- **签到与累计奖励**：完成当日签到；累计签到达到门槛的奖励（话费券/流量券）自动领取，热门奖励被领光时会在推送中如实说明；
- **AI豆任务**（`--tasks`）：自动完成任务列表中可线上完成的部分（功能体验/福利活动/业务办理等区），外部合作区任务需要真实进入合作方 App，由合作方记账，脚本不做；
- **拓展活动**（`--games`）：周六游戏中心、追剧领福利等页面的打卡、任务与抽奖。内置窗口闸门：未到开放窗口只查余额不消耗；「追剧领福利」每日视频任务自动完成，周日最多 2 次，每次 +1 次抽奖机会；
- **周三充值日**（`--wed`）：详见下一节。

## 周三充值日 `cmcc_wed.py`

活动玩法：做任务攒抽奖次数 → 抽拼图碎片 → 集齐解锁话费券（95折 4片 → 9折 6片 → 8折 9片，依次解锁）。

```bash
python3 cmcc_wed.py                     # 进页 + 自动任务 + 抽光当日次数 + 集齐自动领券
python3 cmcc_wed.py --dry-run           # 只查次数/拼图进度/任务状态
python3 cmcc_sign.py --wed              # 或挂在主签到后一起跑
```

自动化的内容：

- **进页**：「每日登录」任务自动 +1 次；
- **任务**：游戏日/视频日、一豆有好礼、看精彩视频、查话费余额、查账单、瓜分话费等可线上完成的任务全部自动完成（各 +1 次），服务端新增任务也会自动覆盖；「参与签到并浏览5秒」需在 App 内真实浏览签到页、邀请助力需真实受邀者、充值任务涉及真实消费，这三类不代做；
- **抽奖与领取**：抽光当日全部次数；某档拼图集齐后自动进位下一档并领取该档话费券（奖励月底清零，已领过的不会重复领）；
- **周三 8 点秒杀**（`--seckill`）：自动校准服务器时钟，到点前 0.4 秒开始连发抢券，抢中即停并推送，无库存自动止盈。

```bash
python3 cmcc_wed.py --seckill --dry-run      # 查时钟偏差与场次状态
python3 cmcc_wed.py --seckill                # 周三等 08:00 自动开抢
python3 cmcc_wed.py --seckill --at 12:00:00  # 指定其他场次
```

## 评价有礼 `cmcc_rate.py`

每周做一次 App 满意度评价（满分 10 分得 10 评价币），评价币可兑换流量/话费券（如 2 元话费券 20 币，每月限兑 4 次，活动结束清零）。

```bash
python3 cmcc_rate.py --dry-run              # 查评价机会/币余额/档位（只读）
python3 cmcc_rate.py                        # 本周未评则自动满分评价
python3 cmcc_rate.py --exchange             # 攒够 20 币自动兑「2元话费券」（不足跳过）
python3 cmcc_rate.py --exchange <prizeId>   # 兑指定档位
```

每日运行亦可（按周幂等，重复运行不会重复评价）。档位与所需评价币以 `--dry-run` 实时输出为准。

## AI豆苗养成记 `cmcc_seed.py`

移动爱购「AI豆苗养成记」：每日签到、浏览/直播/分享任务，完成后自动领取阳光值，攒够可在活动页兑换会员、外卖券等权益。

```bash
python3 cmcc_seed.py --config config2.json            # 签到 + 做任务 + 领阳光值
python3 cmcc_seed.py --config config2.json --dry-run  # 只查签到/任务/待领阳光值
python3 cmcc_sign.py --seed --config config2.json     # 挂在主签到脚本后一起跑
```

**无需配置**：脚本会自动用 `cmcc_session.py` 现签一张 `Comment=SessionServer-unity`
会话当 ticket（实测该 cookie 可直接换到 `userLoginV2` 的 token），因此 AI豆苗不再需要抓包。

如需手工指定（例如没有本地 profile），也可配置 `coc3_ticket`：Proxyman 过滤
`cache_server/api/cache`，任选一条 `client.app.coc.10086.cn` 请求，整串复制其 `cookie`
请求头（`JSESSIONID=...; UID=...; Comment=SessionServer-unity; ...`）。该接口为高频上报，
App 正常使用即可抓到，无需冷启动。手工 ticket 会随时间失效，自动现签则不会。

`python3 cmcc_seed.py --check-auth` 可随时验证凭证是否有效。

自动完成：每日签到、3 个每周浏览任务、每日看直播、每日分享，以及任务完成后的阳光值领取；订购会员、邀请好友、关注公众号/微博不代做。

## AI豆兑换话费券 `cmcc_gold.py`

签到有礼页「签到专属AI豆兑换」商城：话费券每日限量、先到先得，AI豆 1:1 抵扣月度话费额度。脚本按面额从高到低顶格兑换：**5元 → 2元 → 1.5元 → 1元话费券**，兑完一张重取余额继续匹配；0.5 元档与「充值加赠券」不兑。每件商品每期限兑一次，AI豆不足/当日抢光/已兑过均安全跳过，重复运行幂等；只有兑到券（或异常失败）才推送。

```bash
python3 cmcc_gold.py --config config.json         # 自动顶格兑换并推送
python3 cmcc_gold.py --config config.json --dry-run  # 只查余额/各档库存
python3 cmcc_sign.py --tasks --gold               # 先做 AI豆任务攒豆，再自动兑换
```

## 假期限时秒杀 `cmcc_seckill.py`

「签到有礼」页的限时秒杀（如 5 元话费加赠券）：完成当日签到即获资格，每日 12:00 开抢、数量有限。会话与配置和主脚本完全共用。

```bash
python3 cmcc_seckill.py --dry-run    # 查场次/校时/资格（未签会自动补签获资格）
python3 cmcc_seckill.py --once       # 立即试发一发，验证响应
python3 cmcc_seckill.py              # 常驻等到下一场自动开抢
python3 cmcc_seckill.py --at 11:59:50 --interval 0.2   # 调参
```

默认提前 0.4 秒出手、每 0.35 秒一发、最多 120 发；抢完或达到限次即停。退出码 `0`=抢到、`1`=未中，便于外层脚本判断。非活动日运行会因无场次推送异常。

## 话费余额查询 `cmcc_fee.py`

查询实时话费余额并推送（走充值页通道，需额外安装 `cryptography`，requirements.txt 已包含）。会话为半自动：服务端要求 App 签发的 `jsessionid-cmcc`，获取步骤：

1. 手机保持代理，在 App 内打开一次「充值页」；
2. 抓包工具里找任意 `touch.10086.cn` 请求，复制 Cookie 中 `jsessionid-cmcc=` 的值；
3. 填入配置的 `fee_session_cookie`。

![话费会话抓包示例](images/fee-session-capture.png)

```bash
python3 cmcc_fee.py --config config.json    # 查询并推送话费余额
```

会话失效后脚本报 `500003` 并提示，重新抓一次即可；查询本身只读。

## 流量 Widget（`cmcc_flow.py` + `flow.js`）

iPhone 桌面小组件实时显示剩余流量、各流量包各自的用量与有效期。Mac 上抓接口、iPhone 上只读一个本地 JSON。

```bash
python3 cmcc_flow.py --self-test   # 离线自检（用 fixtures/flow_sample.json 验解析）
python3 cmcc_flow.py --dry-run     # 真抓一次，只打印不落盘
python3 cmcc_flow.py               # 抓取 + 写 iCloud + 按需推送
python3 cmcc_flow.py --install-launchd   # 同步 flow.js + 加载 launchd：每 15 分钟，00:00-07:00 自动跳过
```

数据流：`cmcc_flow.py` 复用 `cmcc_session` 落盘的会话（8 小时窗口，**不需要再抓包**；只有接口回
`410000` 或真机 App 重新登录把会话顶掉时才清缓存重签——若重登已使模板 `t` 失效，则需先重抓模板；重签在**同一轮里立刻做一次**，Widget 不会白等一个刷新周期）→ 调
`clientaccess.10086.cn` 的套餐余量接口 → 归一化成 `~/Library/Mobile Documents/iCloud~dk~simonbs~Scriptable/Documents/flow_<尾号>.json`。
每轮还会写一份带时间戳的 `flow_<尾号>_<epoch>.json`：同一个文件名反复原地覆盖时，手机上的 iCloud
副本会卡在 0 字节、`downloadFileFromiCloud` 变成空操作（日志 `raw=0`），而 Mac 侧 bird 其实每轮都上传成功；
换新文件名手机才会重新下载。Widget 优先读最新的时间戳快照，固定名继续写以兼容旧脚本，
24 小时前的轮转文件自动清理。

装 Widget（一次性）：

1. iPhone 装 [Scriptable](https://apps.apple.com/app/scriptable/id1405459188)（免费）并打开一次；
2. `--install-launchd` 会顺带把 `flow.js` 拷进 Scriptable 的 iCloud 目录；之后每轮 `cmcc_flow.py` 都会检查并自动同步
   `flow.js`（源码变了才拷，手机上报告的版本还是旧的会补拷一次）——改完 Widget 脚本不用再手动重跑命令；
3. 长按桌面 → 加 Scriptable 小组件 → 选中号或小号 → 长按组件「编辑」→ Script 选 `flow.js`，Parameter 填手机尾号（如 `9819`）。

配色跟随系统深浅模式（`Color.dynamic`）；进度环是 `DrawContext` 位图，只能吃静态色，按 `Device.isDarkMode` 取（小组件进程里这个值恒为 false，所以环心的百分比/「可用」改用 `Color.dynamic` 文字叠在图上，否则深色模式是黑字；竖排 stack 里的文字只占内容宽度、按左对齐摆，环心文字要左右各垫一个可伸缩 spacer 才居中）。想让它「看起来透明、透出壁纸」：
iOS 不允许第三方小组件真透明（`Color.clear()` 会渲染成白底），只能把桌面截图按小组件所在位置裁成
`flow_bg_<尾号>.jpg` 放进 Scriptable 的 iCloud 目录（可用 [no-background](https://github.com/supermamon/scriptable-no-background)
或 [mzeryck 的脚本](https://gist.github.com/mzeryck/3a97ccd1e059b3afa3c6666d27a496c9) 生成）。有这张图就当背景图用，没有则退回纯色底；
换壁纸或挪动小组件后需重新裁一张。系统强调色 iOS 不向第三方小组件暴露，无法自动跟随。

显示口径：只统计**通用流量**（`flowtype=0`），定向流量不展示；**接口一条发放记录就是一行，不按 `planID` 合并**
（`统一营销流量日包-100MB` 每次发奖都是一条新记录、复用同一个 `planID`，合并会变成「100MB 的包 /400MB」；
上月结转与本月包也因此各自成行）；
流量包按**扣缴顺序**排，不是单纯按到期时间：先按**流量等级**（限时类的日包/7天包/周末包/小时包/闲时包整档先扣，等级高于常规通用包，跨等级不看日期），等级内才「先到期先用」；同一到期先扣上月结转、再先生效先用；主套餐的 `expireDate` 是合同到期（如 2029 年），按真实日期排在后面，先到期的一次性包/加购包在前（实测关怀包在扣、主套餐不动）；**已用尽或已过期的包不展示**（不贡献剩余量，大号末尾只报个数）。
小号=总量+百分比环；中号=总量进度环（弧长=整体可用比例，圆心写同一比例）+ 彩色分段环（各包剩余量占剩余总量的比例，一人一色，下方包名前的圆点与扇段同色，超出的包合并成灰色「其它」）+ 前 3 个包（超出显示「还有 N 个」）+ 最近失效或刚用完的 1 个（带失效/用完时间；「用完时间」接口不给，取 Mac 首次观测到归零的快照，15 分钟粒度）；大号=总量+近 7 天日均/按此速度可用天数+全部包。

推送（Bark）：剩余低于 10% 或 1 GB 每天一条；某个流量包用完推一次；连续失败 3 次推一次，恢复后再推一次。

Widget 端排障：每次刷新都会往 Scriptable 的 iCloud 目录追加一行 `flow_widget_<尾号>.log`
（`存在/已下载/下载结果/目录里有哪些 flow_*.json/剩余量`），Mac 上直接看

```bash
tail -20 ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/flow_widget_9819.log
```

出现 `MISS ... dl:Error` 即 Widget 跑了但下载失败（iCloud 没同步/无网络）；`dir=[flow_9819.json.icloud]`
说明文件只在云端没落地；`exists=true raw=0` 是文件在却读不出来，此时显示手机上本地缓存的上一份快照
（`flow_9819.cache.json`，头部的「x 分钟前」标黄），读成功后缓存自动刷新。新版脚本会依次尝试最新的
时间戳快照，日志里的 `src=` 表示这次实际读的是哪个文件；`src=` 一直停在旧文件说明 iCloud 连目录
元数据都没同步下来；
日志里的 `v5` 是脚本版本标记：一直停在旧版本（比如 `v2`）说明手机跑的还是老 `flow.js`，
新读法没生效——正常情况下 Mac 每轮会自动同步 `flow.js`，`cmcc_flow.py` 的输出里会有一行
`已同步 flow.js(v5) → ...`；
日志为空则说明 Widget 根本没刷新过（脚本没选对/被系统限流）。日志只保留最近约 12KB。

接口与加密（2026-11-20 实测，与 [ha-china-mobile](https://github.com/margrop/ha-china-mobile) 的 `BIZ_KEYS` 一致）：

| 项 | 值 |
|----|----|
| 接口 | `POST https://clientaccess.10086.cn/biz-orange/BH/newPlanRemainQry/getNewPlanRemainQry` |
| 请求体 | `AES-128-CBC(bAIgvwAuA4tbDr9d / 9791027341711819)`；`reqBody.cellNum` 是**明文手机号** |
| 响应体 | `AES-128-CBC(GS7VelkJl5IT1uwQ / 9791027341711819)`；线上单层 base64，HAR 里是两层 |
| `x-qen` | `2`（业务接口，登录接口是 `14`） |

关键字段：`planRemianFlowRes[].planRemianFlowInfoRes[]` 的 `planName` / `validDate` / `expireDate` / `expireFlag`，
以及 `flowInfoRes[]` 的 `totalRes` / `usedRes` / `remainRes` / `unit`（`03`=MB，`04`=GB）。

## 中国移动云盘签到 `cmcc_yunpan.py`

移动云盘（云朵中心 / 云盘专属 AI豆）签到脚本，与上面中国移动 App 脚本的凭证完全独立，**不读取 `config.json`**，只读取环境变量：

| 变量 | 必需 | 说明 |
|------|------|------|
| `ydyp_ck` | 是 | `authorization#手机号[#jwtToken][#deviceId]`，多账号用 `@` 分隔；一般填 `authorization#手机号` 即可 |
| `ydyp_ua` | 是 | 自己手机的完整 User-Agent（含结尾 `MCloudApp/版本`）；必须与设备令牌配套 |
| `ydyp_device_token` | 强烈建议 | 真机设备令牌（约 88 字符 base64）；不填签到/领记录豆可能返回 `614` |
| `ydyp_device_id` | 否 | 全局默认设备号 UUID；留空时脚本按账号手机号派生 |
| `ydyp_upload_fill` | 否 | 是否补足上传任务，默认 `0`；上游实测无效，建议保持 `0` |

依赖：`httpx`、`requests`（`pip3 install -r requirements.txt`，青龙在依赖管理里安装 `httpx`）。

### 抓包获取授权

1. 手机安装 Reqable 并信任证书，打开 HTTPS 抓包（没有 root 的手机若 App 拒绝抓包，可先用浏览器登录云朵中心 H5 `m.mcloud.139.com` 拿 `authorization`，但 `ydyp_ua` 和 `ydyp_device_token` 仍需从 App 请求里取）。
2. 打开「中国移动云盘」App，进入云朵中心 / AI豆页面，让页面产生 `m.mcloud.139.com` 请求。
3. 任选一条发往 `m.mcloud.139.com`（或 `user-njs.yun.139.com`）的请求，复制请求头：
   - `authorization`：整串复制，通常形如 `Basic bW9iaWxl...`，作为 `ydyp_ck` 的第 1 段；
   - `User-Agent`：整串复制，填到 `ydyp_ua`。
4. 取设备令牌 `ydyp_device_token`：在抓包记录里搜 `receiveV3`，打开那条 POST，复制请求体里的 `deviceId` 整串（约 88 字符 base64，形如 `AbCd...==`）；如果暂时没有 `receiveV3`，也可以看 `startSignIn` 请求 URL 参数里的 `deviceId`，或 `exchangeV3` 请求体里的 `deviceId`。注意不要把 `tyrzLogin` 请求体里的 UUID 设备号当成这个设备令牌。
5. 拼接 `ydyp_ck`：
   ```text
   authorization#手机号
   ```
   例如：
   ```text
   ydyp_ck=Basic bW9iaWxl...xxx#13800000000
   ```
   也可以在手机号后追加可选的第 3、4 段：`authorization#手机号#jwtToken#deviceId`。多账号用 `@` 分隔。

配置完后先跑只读自检（不签到、不领豆、不抽奖）：

```bash
python3 cmcc_yunpan.py --check
```

- 返回 `05050006 暂无权限`：`authorization` 已过期或复制不完整，重新抓包；
- 签到/领记录豆返回 `614/615`：检查 `ydyp_device_token` 是否填了，以及 `ydyp_ua` 是否和抓包设备一致；
- `authorization` 有效期约 30 天，过期后替换 `ydyp_ck` 即可。

## 中国联通全任务 `unicom/unicom_daily.py`

联通部分来自 `yang7758258/ohhh_QL-Script` v1.3 + `yule153604/cu-tools`（经 `bestmjj/carrier-daily` 整理），本仓库把**完整可执行任务链**收进 `unicom/` 目录，而不是只保留签到：

```
unicom/
├── unicom_daily.py      # 青龙单任务入口：先跑主脚本，再跑 cu-tools 扩展
├── unicom_signin.js     # 主脚本：签到区、任务中心、月签有礼、话费红包/积分查询
├── unicom_tasks.py      # 包装器：把 chinaUnicom.py 的 10 个模块注入主脚本执行
├── chinaUnicom.py       # 10 个活动模块（见下）
├── unicom_extras.py     # cu-tools 主脚本未覆盖的 3 个扩展活动独立运行器
└── cu_tasks/            # cu-tools 任务实现（通通乡村、福利商城九宫格、好运开转等）
```

覆盖的活动：

- **主脚本**：每日签到、连签奖励、任务中心、月签有礼、话费红包余额、积分查询；
- **`chinaUnicom.py` 10 个模块**：首页签到、联通祝福、天天领现金、权益超市、联通阅读、联通爱听、安全管家、联通云盘、沃云手机、区域专区（新疆 / 河南商都 / 云南）；
- **cu-tools 3 个扩展**：通通乡村（`farm`）、福利商城九宫格（`welfare`）、福利商城好运开转（`slot`）；主脚本未覆盖这 3 个，所以由 `unicom_extras.py` 单独执行。

相比 carrier-daily 原版，本仓库只做了青龙移植适配，未改业务接口：

- 上游文件统一放在 `unicom/`，`unicom_tasks.py`、`chinaUnicom.py` 与主脚本同目录；`unicom_extras.py` 去掉 carrier-daily 的 stdin/JSON 协议，直接读取主脚本写出的 `.unicom_ck.json`；
- `unicom_daily.py` 串联「主脚本（含 10 个模块）→ 3 个扩展任务」，一个青龙任务即可跑完整套；
- 未带入 carrier-daily 的 Web 短信登录管理台、`unicom_auto_login.py` / `cap_solver.py`（需要 Chrome/Playwright 和点选验证码），也未带已结束的「乘风破浪 2026」所需 `lt_cmf2026.py`；`ecs_token` 仍通过抓包写入 `unicom_ck`，过期后重新抓包即可；
- Python 依赖：`requests`、`httpx`、`pycryptodome`、`gmssl`（`requirements.txt` 已更新）；Node 主脚本无第三方 npm 依赖。

### 环境变量

| 变量 | 必需 | 说明 |
|------|------|------|
| `unicom_ck` | 是 | 联通 App 抓包得到的 Cookie 串，至少包含 `ecs_token=eyJ...`；建议整段复制 `Cookie`，例如 `ecs_token=eyJ...; custId=18500000000`，脚本从 `custId`/`u_account`/`c_mobile` 识别手机号 |
| `unicom_all` | 否 | 是否执行 `chinaUnicom.py` 10 个模块，默认 `on` |
| `unicom_all_skip` | 否 | 跳过指定扩展模块，逗号分隔（如 `woread,aiting`，`enable_` 前缀可省略） |
| `unicom_woread` | 否 | 是否执行「联通阅读」，默认 `on`；阅读耗时较长，想缩短可设 `off` |
| `unicom_cmf` | 否 | 「乘风破浪 2026」云盘活动，默认 `off`（活动已结束且未带 `lt_cmf2026.py`，无需打开） |
| `unicom_push` | 否 | 主脚本是否推送，默认 `on`；不想推送可设 `off`，结果仍会打印到青龙日志 |
| `UNICOM_EXTRAS` | 否 | 是否执行 cu-tools 3 个扩展任务，默认 `on`；设为 `off` 可只跑主脚本和 10 个模块 |
| `EXTRAS_TASKS` | 否 | 扩展任务列表，默认 `farm,welfare,slot`；`cu_tools` 全部可选名称：`farm`（通通乡村）、`welfare`（福利商城九宫格）、`slot`（好运开转）、`market`（权益超市）、`sign`（签到区）、`sec`（安全管家）、`shangdu`（商都福利）、`uphone`（云手机积分）、`woread`（沃阅读积分）、`xj`（新疆联通）。后 7 个与主脚本模块功能重叠，carrier-daily 默认不跑，需要时再手动加 |
| `unicom_probe` | 否 | 设 `on` 时主脚本只查询状态、不签到不做任务，适合首次验证 token；做探针时同时设 `UNICOM_EXTRAS=off` |
| `unicom_debug` | 否 | 设 `on` 打印主脚本原始请求报文，排查接口时用 |

多账号：`unicom_ck` 每行填写一个账号的 Cookie（换行分隔）；主脚本与扩展任务都会按账号逐个执行。

### 抓包获取 `ecs_token`

1. 手机安装 Reqable / Proxyman，信任证书并开启 HTTPS 抓包；
2. 打开「中国联通」App，进入首页签到 / 积分 / 我的红包等页面，触发 `act.10010.com` 或 `activity.10010.com` 的请求；
3. 任选一条发往 `act.10010.com` 或 `activity.10010.com` 的请求，打开「请求头」，复制整个 `Cookie` 值；
4. 确认 Cookie 里包含 `ecs_token=eyJ...`（很长的 JWT，通常以 `eyJ` 开头）；如果 Cookie 里没有手机号，手动在末尾补 `; custId=你的11位手机号`；
5. 把整串 Cookie 填入青龙环境变量 `unicom_ck`（一个账号一行）。

首次先做只读探针（在 `unicom/` 目录下执行）：

```bash
unicom_probe=on UNICOM_EXTRAS=off python3 unicom_daily.py
```

看到账号状态为已登录、正常返回签到/红包/积分信息后，再正常运行完整任务：

```bash
python3 unicom_daily.py
```

也可以分别运行主脚本和扩展任务：

```bash
node unicom_signin.js
python3 unicom_extras.py --cache .unicom_ck.json --tasks farm,welfare,slot
```

- 日志出现 `0001 未登录` / `ecs_token 已失效`：重新抓包替换 `unicom_ck`；
- 上游实测 `ecs_token` 至少可跨天使用（≥25 小时）；本仓库没有带自动登录和登录态轮换（需要 Chrome/Playwright 或 carrier-daily 的短信登录管理台），失效后替换 `unicom_ck` 即可；
- 运行缓存 `.unicom_ck.json`（主脚本写入）和 `unicom/unicom_token_cache.json`（`chinaUnicom.py` 写入）都含登录态，已在 `.gitignore` 中忽略，不会入库。

## 定时任务

macOS crontab 示例（按需取舍，路径替换为实际目录）：

```bash
# 每天 6:00 主脚本（签到+领奖+AI豆+拓展+周三充值日），随机延迟半小时内
0 6 * * * cd /path/to/cmcc-auto-checkin && /usr/bin/python3 cmcc_sign.py --tasks --games --wed --delay 1800 >> sign.log 2>&1

# 周三 7:55 充值日秒杀（仅活动期需要挂着）
55 7 * * 3 cd /path/to/cmcc-auto-checkin && /usr/bin/python3 cmcc_wed.py --seckill >> wed_seckill.log 2>&1

# 每周一 9:17 评价有礼
17 9 * * 1 cd /path/to/cmcc-auto-checkin && /usr/bin/python3 cmcc_rate.py --exchange >> rate.log 2>&1

# 流量 Widget：每 15 分钟（建议用 `python3 cmcc_flow.py --install-launchd` 装 launchd，休眠时不跑）
*/15 7-23 * * * cd /path/to/cmcc-auto-checkin && /usr/bin/python3 cmcc_flow.py >> flow.log 2>&1
```

分钟刻意避开整点，配合 `--delay` 随机延迟降低风控风险。GitHub Actions 亦可（secrets 里配 `CMCC_APP_TOKEN`、`CMCC_PHONE` 等环境变量即可，无需 config 文件）；注意在 App 内切换账号登录会使 `app_token` 失效，云上定时请留意推送的失败告警。

## 青龙面板部署（青龙定向优化 fork）

本 fork（`qishan-code/cmcc-sign-qinglong`）在原版基础上做了以下青龙适配，**未改动业务逻辑与接口**：

- 移动核心 6 个定时脚本顶部带 `# cron: ...` 与 `# new Env('...')` 注释，用面板「订阅」拉取后会自动识别定时与任务名并建好任务；联通 `unicom/unicom_daily.py` 是完整任务入口，带到脚本目录后在面板手动建一个任务即可；
- 所有脚本 `--config` 的默认值改为**脚本自身同目录**的 `config.json`（`Path(__file__).resolve().parent / "config.json"`），因此面板自动生成的 `task <命名空间>/<脚本>.py` 不依赖当前工作目录也能读到配置；联通脚本也在 `unicom/` 目录内按自身目录读写 `.unicom_ck.json` 缓存；
- 其它脚本（`cmcc_fee.py`、`cmcc_flow.py`）同样按脚本同目录找配置，但默认不建任务（原因见第 4 节）。

### 1. 新建订阅

青龙面板 → 订阅管理 → 创建订阅：

| 字段 | 填写 |
|------|------|
| 名称 | `cmcc-sign-qinglong` |
| 类型 | 公开仓库 |
| 链接 | `https://github.com/qishan-code/cmcc-sign-qinglong.git` |
| 分支 | `main` |
| 定时规则 | `0 0 * * *`（每天拉一次即可） |
| 白名单 | `cmcc_sign.py\|cmcc_wed.py\|cmcc_rate.py\|cmcc_seed.py\|cmcc_gold.py\|cmcc_seckill.py\|cmcc_yunpan.py\|unicom/unicom_daily.py\|unicom/unicom_signin.js\|unicom/unicom_extras.py` |
| 黑名单 | 留空 |
| 依赖文件 | `cmcc_extra\.py\|cmcc_session\.py\|unicom/(unicom_tasks\.py\|chinaUnicom\.py\|cu_tasks/.*)` |
| 扩展 | 留空（默认 `py`） |

- 面板的 `ql repo` 只把**白名单**里的文件复制并建成任务；**依赖文件**里的文件只复制、不建任务。
- 创建后点「运行」，首次拉取会在脚本管理里生成命名空间目录（如 `qishan-code_cmcc-sign-qinglong`）并自动创建 6 个任务。
- 首次拉取完成后，建议把该订阅的「自动添加任务 / 自动删除任务」都关掉：面板靠 `task <命名空间>/<脚本>` 命令格式判断任务归属，之后如果你手工改过任务命令，再次拉取可能重复建任务。
- 后续同步上游：`git fetch upstream && git merge upstream/main`（`upstream` 指向 `mli84/cmcc-auto-checkin`），保留本 fork 的青龙适配提交即可。

### 2. 安装 Python 依赖

面板 → 依赖管理 → Python → 安装：`requests`、`httpx`、`cryptography`、`pycryptodome`、`gmssl`（`httpx` 仅 `cmcc_yunpan.py` 使用；`cryptography` 仅 `cmcc_fee.py` 话费查询使用；`pycryptodome`、`gmssl` 供联通 `chinaUnicom.py` 与 `cu_tasks` 使用，不跑联通任务可以不装）。`unicom/unicom_signin.js` 是纯 Node 脚本，不需要额外 npm 依赖。

### 3. 放置配置

脚本会被复制到 `/ql/data/scripts/<命名空间>/`（以面板「脚本管理」实际显示的目录为准）。把 `config.example.json` 复制为该目录下的 `config.json`，按上文「获取凭证」「配置说明」填好 `app_token` 等字段即可。

多账号：同一目录下放 `config2.json`、`config3.json`…，任务命令里用 `--config` 指定（`config*.json` 已被 `.gitignore` 忽略，不会提交到 git）。

### 4. 自动创建的任务与推荐调整

默认自动建 6 个任务（时间均为北京时间）：

| 任务名 | 脚本 | 定时 | 默认行为 | 建议 |
|--------|------|------|----------|------|
| 移动每日签到 | `cmcc_sign.py` | `26 6 * * *` | 仅每日签到 | 建议把命令改为 `cd /ql/data/scripts/<命名空间> && python3 cmcc_sign.py --tasks --games --wed --delay 1800`，一次性跑签到+领奖+AI豆+拓展+周三充值日 |
| 移动周三充值日 | `cmcc_wed.py` | `41 6 * * *` | 周三充值日拼图任务+抽奖 | 保留；如要抢周三充值日秒杀，另建一个每周三 `55 7 * * 3` 的任务：`cd /ql/data/scripts/<命名空间> && python3 cmcc_wed.py --seckill` |
| 移动评价有礼 | `cmcc_rate.py` | `12 9 * * 1` | 满分评价 | 想顺手用评价币兑换就改为 `... cmcc_rate.py --exchange` |
| 移动AI豆苗 | `cmcc_seed.py` | `33 6 * * *` | 做任务+领阳光值 | 保留 |
| 移动AI豆兑换 | `cmcc_gold.py` | `47 6 * * *` | 兑换话费券 | 保留 |
| 移动限时秒杀 | `cmcc_seckill.py` | `52 11 * * *` | 常驻等到下一场（默认最近未开始场次）开抢 | 活动期保留，长期无活动可禁用 |

`--tasks --games --wed --delay 1800` 等参数无法写进 `# cron` 头自动生成的面板命令里，需要在面板里手工改一次（改完记得关订阅的自动删/增任务）。

**不自动建任务的两个脚本：**
- `cmcc_fee.py`：话费余额查询，`fee_session_cookie` 会话仅约 180 秒有效，需要现抓现跑，不适合定时；
- `cmcc_flow.py` (+ `flow.js`)：流量余量写 iCloud Drive 给 iPhone Scriptable Widget 用，是 macOS 场景，青龙容器里没有 iCloud 目录。

需要时可在面板手动新建任务，命令同样推荐 `cd /ql/data/scripts/<命名空间> && python3 cmcc_xxx.py --config config.json ...`。

**联通全任务**：`unicom/unicom_daily.py` 不在自动建任务名单里，配置好 `unicom_ck` 后在青龙面板手动新建一个任务即可：

- 命令：`cd /ql/data/scripts/<命名空间>/unicom && python3 unicom_daily.py`
- 定时：建议 `45 8 * * *`（每天 08:45，上游推荐时间）
- 环境变量：`unicom_ck` 必填；保持 `unicom_all=on`（默认）、`unicom_cmf=off`、`unicom_woread=on`（想缩短时间可设 `off`）、`UNICOM_EXTRAS=on`（默认）；需要推送就保持 `unicom_push=on`。
- 这个任务会先执行 `unicom_signin.js`（含 `chinaUnicom.py` 10 个模块），再执行 `unicom_extras.py` 的 3 个扩展任务；日志中会分别看到 `[unicom] 1/2`、`[unicom] 2/2` 和 `[extras]` 前缀。

## 常见问题

- **什么时候需要重新抓包？** 首次配置抓一次（取 `app_token` 与会话模板）。此外模板里的 `t`
  （一键登录票据）**约 30 天到期**，或在 App 内重新登录后作废，这时必须重抓 `uamonekeylogin`
  并用 `--har` 重新导入；`app_token` 的 JSESSIONID 会话闲置被回收**不用**重抓，会自动现签恢复（见「自动恢复」）；
- **推送里"领不到/已发完"是错误吗？** 不是。累计奖励和秒杀券数量有限，被领光属正常，脚本会如实标注；
- **"今日已签到（服务端幂等）"？** 同一天重复运行脚本安全，不会重复签到或重复领奖；
- **AI豆任务为什么有一些不完成？** 外部合作区（去快手/淘宝/支付宝等）由合作方记账，需真实进入对方 App，脚本整区跳过；充值、公众号、签到页浏览类需真实行为，失败后快速跳过并如实标注；
- **多账号怎么跑？** 每账号一份 config，`--config` 指定，cron 里各加一行；
- **运行有什么风险？** 请控制频率（脚本已内置随机延迟）、仅用于本人号码。详见下方免责声明。

## 免责声明

本项目基于抓包分析的活动接口实现，仅供自动化技术学习与个人效率研究，与中国移动官方无任何关联。使用本脚本自动完成签到、领奖、限时秒杀、满意度评价（尤其是非本人真实意愿的满分评价）等操作，可能违反中国移动 App 用户协议及相关活动规则，涉及奖励领取的真实性与公平性问题，并可能导致账号被风控、奖励清零、限制或封禁；活动接口随 App 版本与运营策略调整可能随时变更或失效。项目涉及的 `app_token`、jwt 缓存与会话 Cookie 均为账号敏感凭证，请妥善保管、切勿外传，因凭证泄露造成的账号损失由使用者自行承担。是否使用、如何使用由使用者自行决定，作者与贡献者不对由此产生的任何账号、财产、法律或其他后果负责。本脚本仅供个人号码自动化使用，请勿高频调用、批量多开或用于商业用途。请遵守平台规则与当地法律法规。
