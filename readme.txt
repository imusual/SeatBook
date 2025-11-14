SeatSelenium.py：包含账户密码，2个模式，一个立即执行登录用于测试，一个到点执行
SeatSeleniumPlus.py：包含账户密码，在SeatSelenium.py基础上修改，增加了2个模式，1012已经调好的版本，选择模式4，6:58登录，7:00抢座

SeatSeConfig.py：不包含账户密码，在SeatSeleniumPlus.py的基础上，增加通过txt文档来读取密码，这样保证密码不会泄露
Seat2.py：不包含账号密码，是其中一个的copy部分，AI生成的原始版本
SeatSeRefresh.py：在SeatSeConfig.py的基础上，在6:59:57启动 → 6:59:58快速选座 → 7:00:00立即提交，缩短选座时间，并增加刷新检查
SeatJS.py：在SeatSeConfig.py的基础上，用JS而不是selenium，提升速度
conseat113.py：在SeatSeConfig基础上，增加刷新网页没反应的机制
libseat113.py：在conseat113.py基础上，增加刷新网页没反应的机制，并增加抢座失败重试机制，主要是针对没选好的时候，点“确定”后，重新抢座
copylib.py：在libseat113.py的复制版本