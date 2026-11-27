# 本机环境与认证操作

项目虚拟环境位于.venv，便携工具位于被忽略的.tools。无需在聊天中提供任何密码、Token或Cookie。数据库操作见database/README.md。

2026年11月27日已验证用户现有keyring认证有效、仓库可push、Issues启用，并完成首次正常同步；不需要重新登录或创建Token。下面认证步骤仅供新环境参考。最新推送一致性凭证位于evidence/environment/local-verification/github-sync。

## GitHub浏览器认证

GitHub CLI下载到.tools/gh，实际路径可在evidence/environment/github-cli-install.json查询。常见路径为`.\.tools\gh\bin\gh.exe`。

```powershell
Set-Location -LiteralPath 'D:\软件构造\community-service-platform'
.\.tools\gh\bin\gh.exe auth login --hostname github.com --git-protocol https --web
.\.tools\gh\bin\gh.exe auth setup-git
.\.tools\gh\bin\gh.exe auth status --hostname github.com
```

如果实际工具在带版本号子目录，用如下命令找到它：

```powershell
$projectGh = Get-ChildItem -LiteralPath '.\.tools\gh' -Recurse -Filter gh.exe | Select-Object -First 1 -ExpandProperty FullName
& $projectGh auth login --hostname github.com --git-protocol https --web
& $projectGh auth setup-git
& $projectGh auth status --hostname github.com
```

根据终端提示在自己的浏览器确认账号并输入设备码。不要把密码、Token、设备码或凭据文件发给我。CLI将凭据保存到用户本机的凭据配置，不写入项目。完成后只需告知“已认证”；之后只做正常推送及授权Issues操作，不修改仓库设置或强推。

## 浏览器

本阶段使用无头模式实际启动浏览器并访问本项目首页；这只证明工具链及基础页能运行，不代替后续完整3×3兼容性测试。Selenium缓存优先放.tools/selenium，浏览器截图及结果放evidence/construction/lab01。安装/驱动失败如实保留，下阶段前处理，不伪造启动成功。
