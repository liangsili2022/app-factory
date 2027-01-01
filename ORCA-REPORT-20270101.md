# app-factory 审查报告（2027-01-01）

执行者：Grok。工作树：`/Users/liangsili/orca/workspaces/app-factory/app-factory-review-20270101`。未改 `~/Developer/app-factory`。未上架、未合并、未读密钥值。

## 现状（开工时）

- 分支 `app-factory-review-20270101`，HEAD `5f999aba8223d8706090bc752f5d604b776d5b13`（`docs: mark tested agents, add X cover`，2026-10-21）。
- 与 `origin/main` 相同。`git fetch origin` 后没有超前或落后的提交。工作树干净，没有需要保留的未提交改动。
- 远程：`https://github.com/liangsili2022/app-factory.git`。README 里的 clone 地址原先写成了 `huppy-ai/app-factory`，已改成这个远程。
- 另一份 worktree：`/Users/liangsili/orca/app-factory` 在 `main`，同一提交。本分支未合并。
- 开工时 `app-factory` 不在 PATH。测试用 `python3 -m unittest`（11 项通过）。本机没有 pytest。

定位：概念验证。CLI 能做体检、初始化模板、跑 4 个本地门禁、列出并导出 10 个 skill。它不启动任何 Agent，也不形成安装、使用、付费或发布的业务闭环。

## 审查清单

### P0

1. **技能导出会删掉用户已有目录。** `skills --export` 对同名路径执行 `shutil.rmtree`。`systematic-debugging` 等名字和本机 Superpowers / Claude skills 重合，导出会直接覆盖。
2. **Gate 4 在没有编译时仍判通过。** 空目录返回 `passed=True`，附一句 “Skipped native build”。这和 README “只有编译器 exit code 0 才放行”相反，正是它自己要防的“自称成功”。

### P1

3. **假编译被当成编译。** Xcode 工程只跑 `xcodebuild -showsdks`。没有 `build` script 的 `package.json` 跑 `npm run build --if-present`（脚本不存在时 exit 0）。`go.mod` 完全不识别，README 却写了 Go。
4. **Gate 3 扫不全，也读不懂自己的审查模板。** `-----BEGIN RSA/EC/OPENSSH PRIVATE KEY-----` 匹配不到（只认 `BEGIN PRIVATE KEY`）。`.env.local` 不扫。`docs/REVIEW.md` 只找 `status: failed` 和 `[critical]`，模板实际是 `**Status**` 和 `### High`，High 发现不会挡发布。
5. **Gate 1 接受 init 模板原文。** 本仓库自己的 `docs/PRD.md` 当时就是未填写的占位句，门禁仍通过。
6. **失败重跑后 `completed` 仍为 true。** 缺目录时 `run_all_gates` 在写 `.app-factory-state.json` 时抛 `FileNotFoundError`，门禁结果出不来。损坏的状态文件被静默丢掉。
7. **命令按空格拆，引号无效。** `python3 -c 'import sys; sys.exit(0)'` 会被拆碎并以 exit 1 失败。`execute_shell(env=...)` 会换掉整个环境，PATH 丢失，命令找不到。
8. **doctor 把超时和失败的 `--version` 当成可用。** 本机 `hermes --version` 超过 8 秒无返回，旧逻辑仍画勾。串行体检约 13.3 秒，主要耗在这次挂起。
9. **`.env.example` 写了 `AUTO_FIX_TESTS=true` 和 `MAX_FIX_ROUNDS=3`，代码从不读取。** 没有重试，也没有自动改测试。
10. **CLI 成功/失败句把 `\\n` 印成字面量。** `check` 的输出把 Gate 名印成 `Gate 1: Gate 1: ...`。

### P2（本轮未改行为，见文末）

- 流水线从不调用 claude / codex / hermes / grok。多 Agent 矩阵是文档和 skill，不是运行时。
- Flutter 门禁是 `flutter analyze`，Python 是 `compileall`（语法），都不是商店包。
- 非 editable 的 wheel 不带 `skills/`。文档中的安装方式是 `pip install -e .` 和 `./bin/app-factory`，这两条可用。
- 密钥扫描是正则，不读 Markdown，跳过大于 1MB 的文件和 `build` / `dist` / `vendor`。会漏，也会误报。
- Gate 1 只拒绝空正文和 init 占位句，不判断需求写得好不好。

安全路径：命令走参数数组，没有 `shell=True`。扫描结果只写文件和类型，不写匹配到的原文。本轮没有读取 `.env` 或密钥的值。

## 已修（1.0.1）

- Gate 4 选不到真实命令就失败。Xcode 要求调用方传 `--build-cmd`。没有 build script 不再用 `--if-present`。识别 `go.mod` 为 `go build ./...`。引号命令用 `shlex` 拆开。
- Gate 3 能认出 RSA / EC / OPENSSH / DSA / PKCS#8 私钥头，并扫描 `.env`、`.env.local` 及常见源码后缀。`REVIEW.md` 的模板占位、`FAILED`、Critical / High 条目会挡住。发现项不含密钥原文。
- Gate 1 拒绝 init 模板原文。本仓库 PRD / TASKS 改成与实现一致的短文，因此 `gate 1` 能通过。
- Gate 2 在默认 `pytest` 且本机没有 pytest、但有 `tests/` 时，改跑 `python3 -m unittest discover -s tests`。
- 状态：失败会清掉 `completed`；目录不存在不创建、不崩溃；损坏 JSON 挪到 `.bak`。
- `execute_shell` 的 `env` 只覆盖，不丢掉 PATH。
- doctor：非 0 和超时记为不可用；各探针并行。技能导出遇到真实文件或目录就跳过，只替换自己的符号链接。
- `.env.example` 标明这些变量当前不会被读取。README clone 地址改为 `liangsili2022/app-factory`。

## 验证

开工基线：`python3 -m unittest discover -s tests`，11 项通过。

修完：同一命令 **25 项通过**，约 6.5 秒。先写了会失败的测试（缺目录崩溃、`completed` 粘住、导出删目录、超时仍算健康、字面量 `\n`），再改实现。

本仓库实跑：

- `./bin/app-factory doctor`：exit 0，墙钟 5.91 秒（修前同机约 13.34 秒）。核心运行时 3/3。Agent 6/12。Hermes 为 `Timed out after 5s (/Users/liangsili/.local/bin/hermes)`，不再画勾。Muse 现为 `Muse Code 1.5.5`。编译器 4/4。
- `./bin/app-factory check --path .`：exit 0。四门依次通过。Gate 2 实际跑的是 unittest（本机无 pytest）。Gate 4 实际是 `python3 -m compileall -q .`。
- `scan_for_secrets(".")`：0 条。测试夹具里的样本用字符串拼接写进临时目录，源码树里没有连续的密钥形状。

未跑：没有 pytest 的对照安装；没有对真实 Xcode / Flutter 工程做一次完整 `xcodebuild` 或 `flutter build`（避免长时间编译和签名）。

## 未修与原因

- **不新增 Agent 编排、重试或自动改代码。** 任务要求修可验收的缺陷，不把概念验证扩成第二套 Orca。超时现在返回 -1 并失败，只跑一次。
- **不把 Flutter / Python 的默认命令改成商店构建。** `flutter analyze` 和 `compileall` 仍偏轻。Xcode 改为必须显式 `--build-cmd`，避免用 `-showsdks` 假装编译过。
- **不把 `skills/` 打进非 editable wheel。** 现行入口是源码树和 `pip install -e .`，这两条找得到技能目录。
- **不修 Hermes 本身挂起。** 那是 `~/.local/bin/hermes --version` 的行为，不在本仓库。

## 定位

和 Orca 的重叠在“旁边有一群编码 Agent、用 skill 和 worktree 说话”。差异是：Orca 真的调度 worktree、终端和 Agent；本仓库的 orchestrator 只对一个目录按顺序调用本地检查，失败就停。技能包是给别的 Agent 看的说明，不是调度器。

建议：**继续做一个窄的本地发布门，不转型成编排器，也不在这一轮归档或删功能。** 最小闭环是：某个真实仓库在 CI 里跑 `app-factory check`，非 0 就挡住合并。调用方可以是 Orca 里的 Agent，但门禁本身保持无 Agent、无密钥、无上架。若下一轮仍然没有任何仓库接入，再归档成概念样例，避免和 Orca 维持两套“工厂”叙事。

README 里的多 Agent 矩阵应读成“可检测、可导出 skill”，不能读成“会替你调用这些 Agent”。

## 风险与对应测试

| 风险 | 测试 |
| --- | --- |
| 导出仍会替换指向本仓库 skills 的符号链接 | `test_export_does_not_delete_a_real_skill_directory`：真实目录保留 |
| `--build-cmd` 以当前用户权限执行，只是不经 shell | `test_gate4_does_not_pass_when_nothing_compiles` 的引号命令 |
| 正则漏报 / 误报，且不打印原文 | `test_gate3_private_key_and_dotenv_local`、`test_gate3_secret_detection` |
| `compileall` 在同一秒内改文件可能沿用旧 pyc | 测试把语法错误放在另一个目录，避免这个时间戳 |
| doctor 把慢但最终会返回的 CLI 判为超时 | `test_timeout_and_nonzero_are_not_healthy`；Hermes 本次即如此 |

## 下一步

1. Muse 看本分支 PR，不要在本轮合并到 `main`，除非验收通过。
2. 若保留这个项目：挑一个真实小仓库把 `app-factory check` 放进 CI，并给 iOS 工程写明 `--build-cmd`。
3. 单独看 Hermes `--version` 为何超过 5 秒无输出。那不是这次 diff 能修的。
