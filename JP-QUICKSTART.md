# 日本节点自动订阅 + 本地机场合并

这份说明只针对本仓库的日本节点方案。机场订阅地址不会交给 GitHub；它只保存在你自己的电脑上。

## 一、开启每天自动更新

1. 打开本仓库的 **Actions** 页面。
2. 如果 GitHub 提示工作流在 Fork 仓库中默认停用，点击 **Enable workflows** / **I understand my workflows, go ahead and enable them**。
3. 在左侧选择 **Refresh Japan subscription**。
4. 点击 **Run workflow**，分支选 `main`，再点击绿色的 **Run workflow**。
5. 等待本次运行出现绿色勾号。成功后，仓库根目录会出现 `vpngate-jp.yaml`。

工作流每天 UTC 00:00 自动运行，也就是北京时间 08:00；也可以随时手动运行。

## 二、直接使用日本节点订阅

首次工作流成功后，可在 Mihomo 内核兼容客户端中添加这个订阅：

`https://raw.githubusercontent.com/xy13584581521-maker/vpngate-auto-sub/main/vpngate-jp.yaml`

内核需要 **Mihomo 1.19.34 或更新版本**，否则可能无法识别 OpenVPN 节点。

## 三、把你的机场作为前置，生成本地合并配置

在 Windows 上：

1. 下载或克隆本仓库，并在终端进入仓库根目录。
2. 用记事本新建 `airport-subscription.txt`，里面只放你自己的机场 **HTTPS 订阅地址**，不要加引号。
3. 确认电脑已安装 Python 3.10 或更新版本。
4. 在仓库根目录运行：

   `py scripts/build_airport_merge.py`

成功后会生成 `airport-merge.local.yaml`。把它导入 Mihomo 内核兼容客户端，进入 **节点选择 → 总出口** 即可。

配置中的分工：

- **前置**：你的机场节点，负责先连出境。
- **家宽出口**：日本 VPN Gate 志愿者节点，作为最终出口。
- **总出口**：优先走日本节点；日本节点全部不可用时，自动退回机场直连。

以后要刷新本地合并配置，重新运行一次上面的命令即可；脚本会重新读取 VPN Gate 清单。

## 四、隐私与使用提醒

- `airport-subscription.txt`、`airport-merge.local.yaml` 已加入 `.gitignore`，正常情况下不会被 Git 提交。**不要手动强制上传这两个文件。**
- `airport-merge.local.yaml` 内含机场订阅地址，等同于凭据；不要发给别人或上传到公开仓库。
- `vpngate-jp.yaml` 是公开文件，任何人都能读取。VPN Gate 节点由志愿者提供，节点可能随时离线，IP 也可能被网站识别为代理；IP 信誉查询只是粗略筛选，不能保证节点一定是家宽或一定可用。
- 不建议通过公开志愿者节点处理重要账号登录、支付或其他敏感业务。
