# 正式系统测试工具问题记录

应用源码保持82a5645，不将以下测试工具问题算作产品缺陷：

1. 最初在/health的JSON页面测量移动端视口，缺少HTML viewport声明。改为登录HTML页面测量CSS视口，保留原始失败日志和partial.json。
2. 连续切换Selenium Chromium驱动时命令映射/连接配置互相影响。改为三浏览器独立进程、逐实例复制命令映射；使用源码SHA一致的已通过检查点，避免重跑成功组合。
3. Firefox内置JSON查看器页面存储受限制。浏览器测试reset改为进入应用HTML首页，再清空同源存储；Firefox不调用Chromium专属CDP和performance日志。
4. 受控本地代理连接终止产生socket reset日志，按实际请求和SQL结果判定，不作为产品错误。
5. Locust周期CSV末次快照早于停止后在途请求排空。保留原CSV；reconcile_perf_stage05解析同次运行最终终端汇总，并与最终SQL成功预约数核对，不删失败、不重新计量为另一次压测。
6. 历史JUnit中六条数据库隔离保护参数被脱敏成同一显示名。最终清单按原XML出现顺序追加redacted-parameter序号区分；原始XML不改，对应test_database_guard.py中不同参数定义，不把重复执行算成新用例。

最终正式九组合见system-browser/20261128-171501/summary.json。先前失败/中断目录作为工具排查证据保留，最终通过记录明确reused_from来源，不改写历史结果。
