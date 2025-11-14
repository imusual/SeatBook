from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
import time
import schedule
from datetime import datetime, timedelta
import subprocess
import platform
import os

# ============ 新增：读取配置文件函数 ============
def read_config(filename='config.txt'):
    """从txt文件读取学号和密码"""
    try:
        # 检查文件是否存在
        if not os.path.exists(filename):
            print(f"错误：找不到配置文件 {filename}")
            print(f"请在程序同目录下创建 {filename} 文件")
            print("文件格式：")
            print("第一行：学号")
            print("第二行：密码")
            return None, None
        
        # 读取文件
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # 去除每行的空白字符
        lines = [line.strip() for line in lines if line.strip()]
        
        # 检查是否有足够的行
        if len(lines) < 2:
            print(f"错误：{filename} 格式不正确")
            print("文件应包含至少两行：")
            print("第一行：学号")
            print("第二行：密码")
            return None, None
        
        username = lines[0]
        password = lines[1]
        
        print(f"✓ 成功从 {filename} 读取配置")
        print(f"学号: {username}")
        print(f"密码: {'*' * len(password)}")  # 隐藏密码显示
        
        return username, password
        
    except Exception as e:
        print(f"读取配置文件出错: {e}")
        return None, None


class LibrarySeatBooker:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.driver = None
        
    def init_driver(self, headless=False):
        """初始化浏览器"""
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument('--headless')  # 无头模式，不显示浏览器
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        
        # 获取chromedriver路径
        def get_chromedriver_path():
            """尝试获取chromedriver的完整路径"""
            try:
                # 使用where（Windows）或which（Mac/Linux）命令查找
                if platform.system() == "Windows":
                    result = subprocess.run(['where', 'chromedriver'], 
                                         capture_output=True, text=True)
                else:
                    result = subprocess.run(['which', 'chromedriver'], 
                                         capture_output=True, text=True)
                
                if result.returncode == 0:
                    path = result.stdout.strip().split('\n')[0]
                    print(f"[{datetime.now()}] 找到ChromeDriver: {path}")
                    return path
            except:
                pass
            return None
        
        driver_initialized = False
        
        # 方法1：尝试使用Service明确指定路径
        chrome_path = get_chromedriver_path()
        if chrome_path:
            try:
                service = Service(executable_path=chrome_path)
                self.driver = webdriver.Chrome(service=service, options=options)
                driver_initialized = True
                print(f"[{datetime.now()}] ✓ 使用指定路径启动浏览器成功")
            except Exception as e:
                print(f"[{datetime.now()}] 方法1失败: {e}")
        
        # 方法2：让Selenium自动管理（适用于Selenium 4.6+）
        if not driver_initialized:
            try:
                self.driver = webdriver.Chrome(options=options)
                driver_initialized = True
                print(f"[{datetime.now()}] ✓ 使用Selenium自动管理启动成功")
            except Exception as e:
                print(f"[{datetime.now()}] 方法2失败: {e}")
        
        # 方法3：尝试不带任何Service的方式
        if not driver_initialized:
            try:
                service = Service()
                self.driver = webdriver.Chrome(service=service, options=options)
                driver_initialized = True
                print(f"[{datetime.now()}] ✓ 使用默认Service启动成功")
            except Exception as e:
                print(f"[{datetime.now()}] 方法3失败: {e}")
        
        if driver_initialized:
            self.driver.implicitly_wait(10)  # 隐式等待10秒
            print(f"[{datetime.now()}] ✓ 浏览器启动成功")
        else:
            error_msg = """
            ✗ 浏览器启动失败！请尝试以下解决方案：
            
            1. 检查Selenium版本，建议降级到4.9.0：
               pip install selenium==4.9.0
            
            2. 或者使用webdriver-manager自动管理：
               pip install webdriver-manager
               然后运行带webdriver-manager的版本
            
            3. 确保Chrome浏览器和ChromeDriver版本匹配：
               - Chrome浏览器版本：在Chrome地址栏输入 chrome://version
               - ChromeDriver版本：chromedriver --version
               - 版本号的前三位应该一致（如都是141.x.x）
            """
            print(error_msg)
            raise Exception("无法启动Chrome浏览器")
        
    def login(self):
        """登录图书馆系统"""
        try:
            print(f"[{datetime.now()}] 开始登录...")
            
            # 访问登录页面
            self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/login")
            
            # 等待登录表单加载
            wait = WebDriverWait(self.driver, 20)
            
            # 找到用户名和密码输入框
            username_input = wait.until(
                    EC.presence_of_element_located((By.NAME, "username"))
                )
            
            # 查找密码输入框
            password_input = self.driver.find_element(By.XPATH, "//input[@type='password']")
            
            # 输入账号密码
            username_input.clear()
            username_input.send_keys(self.username)
            password_input.clear()
            password_input.send_keys(self.password)
            
            # 查找并点击登录按钮
            login_button = self.driver.find_element(By.ID, "submitBtn")
            
            login_button.click()
            
            # 等待登录成功（检查是否跳转或出现特定元素）
            while "login" in self.driver.current_url.lower():
                time.sleep(1)

            time.sleep(1)
            print(f"[{datetime.now()}] ✓ 登录成功！")
            return True
                
        except Exception as e:
            print(f"[{datetime.now()}] 登录出错: {e}")
            # 保存截图用于调试
            self.driver.save_screenshot(f"login_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False
    
    def select_seat(self, seat_number=144, backup_seat=143):
        """选择座位但不提交"""
        try:
            print(f"[{datetime.now()}] 开始选择座位...")
            
            # 计算明天的日期
            tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
            print(f"预约日期: {tomorrow}")
            
            # 导航到预约页面
            self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/SeatScreening/1")
            time.sleep(2)
            
            # 等待页面加载完成
            wait = WebDriverWait(self.driver, 20)

            # 选择明天的日期
            try:
                tomorrow5 = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '明天')]"))
                )
                tomorrow5.click()
                time.sleep(1.5) #时间缩短了点
            except:
                print(f"[{datetime.now()}] 未找到明天选项，尝试其他定位方式...")

            # 选择校区
            try:
                area5 = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '闵行校区')]"))
                )
                area5.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到闵行校区选项，尝试其他定位方式...")
            
            # 选择5楼
            try:
                floor_5 = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '五楼平面')]"))
                )
                floor_5.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到5楼选项，尝试其他定位方式...")
                
            # 选择A-E区域
            try:
                area_ae = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), 'A-E') or contains(text(), 'A区-E区')]"))
                )
                area_ae.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到A-E区域选项，继续尝试...")

            # 确定选择
            try:
                confirmselect = self.driver.find_element(
                        By.XPATH,
                        "//*[@id='SeatScreening']/div[3]/div[2]/div/div/div[2]/div[2]/div[2]/button"
                    )
                confirmselect.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到确定选择选项，继续尝试...")
            
            # 等待座位图加载
            time.sleep(2)
            
            # 列表模式
            try:
                listmode = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//*[@id='SeatScreening']/div[5]/div/div/div/div[1]/div[2]/div[1]/div[1]/div[2]"))
                )
                listmode.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到列表模式选项，继续尝试...")

            # 尝试选择座位（144或143）
            seat_selected = False
            for seat in [seat_number, backup_seat]:
                try:
                    # 查找座位
                    seat_element = None
                    
                    try:
                        seat_element = self.driver.find_element(
                            By.XPATH, 
                            f"//div[contains(@class, 'btn') and (text()='{seat}' or contains(text(), '{seat}'))]"
                        )
                    except:
                        continue
                    
                    if seat_element:
                        # 点击座位（但不提交）
                        seat_element.click()
                        time.sleep(1)
                        print(f"[{datetime.now()}] ✓ 已选择{seat}号座位，等待提交...")
                        seat_selected = True
                        break
                        
                except Exception as e:
                    print(f"[{datetime.now()}] 选择{seat}号座位失败: {e}")
                    continue
            
            if not seat_selected:
                print(f"[{datetime.now()}] ✗ 无法选择任何座位")
                # self.driver.save_screenshot(f"select_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
                
            return seat_selected
                    
        except Exception as e:
            print(f"[{datetime.now()}] 选择座位出错: {e}")
            self.driver.save_screenshot(f"select_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False
    
    def submit_booking(self):
        """提交预约"""
        try:
            print(f"[{datetime.now()}] 开始提交预约...")
            
            # 查找并点击确认按钮
            confirm_button = None
            try:
                confirm_button = self.driver.find_element(
                    By.XPATH, 
                    "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]"
                )
            except:
                try:
                    confirm_button = self.driver.find_element(
                        By.XPATH,
                        "//button[contains(text(), '确认') or contains(text(), '提交') or contains(text(), '预约')]"
                    )
                except:
                    confirm_button = self.driver.find_element(
                        By.CSS_SELECTOR,
                        "button.confirm, button.submit, button[type='submit']"
                    )
            
            if confirm_button:
                # 4. 等待到7:00:00
                self.wait_until_exact_time()
                # self.wait_until_exact_time(18, 46, 0)
                
                confirm_button.click()
                time.sleep(2)
                
                # 检查是否预约成功
                try:
                    success_msg = self.driver.find_element(
                        By.XPATH,
                        "//*[contains(text(), '成功') or contains(text(), '预约成功')]"
                    )
                    print(f"[{datetime.now()}] ✓ 预约成功！")
                    return True
                except:
                    # 如果没有明确的成功提示，通过URL或页面变化判断
                    if "success" in self.driver.current_url.lower():
                        print(f"[{datetime.now()}] ✓ 预约成功！")
                        return True
                    else:
                        print(f"[{datetime.now()}] ✗ 预约可能失败")
                        self.driver.save_screenshot(f"submit_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
                        return False
            else:
                print(f"[{datetime.now()}] ✗ 未找到确认按钮")
                return False
                    
        except Exception as e:
            print(f"[{datetime.now()}] 提交预约出错: {e}")
            self.driver.save_screenshot(f"submit_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False
    
    def wait_until_exact_time(self, target_hour=7, target_minute=0, target_second=0):
        """等待到精确时间"""
        now = datetime.now()
        target = now.replace(hour=target_hour, minute=target_minute, second=target_second, microsecond=0)
        
        # 如果目标时间已经过了，设置为明天
        if target <= now:
            target += timedelta(days=1)
        
        wait_seconds = (target - now).total_seconds()
        
        print(f"[{datetime.now()}] 当前时间: {now.strftime('%H:%M:%S')}")
        print(f"[{datetime.now()}] 目标时间: {target.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"[{datetime.now()}] 等待 {wait_seconds:.2f} 秒...")
        
        # 粗等待（提前1秒）
        if wait_seconds > 1:
            time.sleep(wait_seconds - 1)
        
        # 精确等待到目标时间
        while datetime.now() < target:
            time.sleep(0.001)  # 1毫秒精度
        
        # print(f"[{datetime.now()}] ⏰ 到达目标时间，立即提交！")
    
    def book_seat(self, seat_number=143, backup_seat=144):
        """预约座位（原有方法，保留用于立即执行模式）"""
        try:
            print(f"[{datetime.now()}] 开始预约座位...")
            
            # 计算明天的日期
            tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
            print(f"预约日期: {tomorrow}")
            
            # 导航到预约页面
            self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/SeatScreening/1")
            time.sleep(2)
            
            # 等待页面加载完成
            wait = WebDriverWait(self.driver, 20)

            # 选择明天的日期
            try:
                tomorrow5 = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '明天')]"))
                )
                tomorrow5.click()
                time.sleep(3)
            except:
                print(f"[{datetime.now()}] 未找到明天选项，尝试其他定位方式...")

            # 选择校区
            try:
                area5 = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '闵行校区')]"))
                )
                area5.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到闵行校区选项，尝试其他定位方式...")
            
            # 选择5楼
            try:
                floor_5 = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '五楼平面')]"))
                )
                floor_5.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到5楼选项，尝试其他定位方式...")
                
            # 选择A-E区域
            try:
                area_ae = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), 'A-E') or contains(text(), 'A区-E区')]"))
                )
                area_ae.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到A-E区域选项，继续尝试...")

            # 确定选择
            try:
                confirmselect = self.driver.find_element(
                        By.XPATH,
                        "//*[@id='SeatScreening']/div[3]/div[2]/div/div/div[2]/div[2]/div[2]/button"
                    )
                confirmselect.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到确定选择选项，继续尝试...")
            
            # 等待座位图加载
            time.sleep(2)
            
            # 列表模式
            try:
                listmode = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//*[@id='SeatScreening']/div[5]/div/div/div/div[1]/div[2]/div[1]/div[1]/div[2]"))
                )
                listmode.click()
                time.sleep(1)
            except:
                print(f"[{datetime.now()}] 未找到列表模式选项，继续尝试...")

            # 尝试预约座位
            success = False
            for seat in [seat_number, backup_seat]:
                try:
                    seat_element = None
                    
                    try:
                        seat_element = self.driver.find_element(
                            By.XPATH, 
                            f"//div[contains(@class, 'btn') and (text()='{seat}' or contains(text(), '{seat}'))]"
                        )
                    except:
                        try:
                            seat_element = self.driver.find_element(
                                By.XPATH,
                                f"//div[@data-seat-no='{seat}' or @data-seat-number='{seat}']"
                            )
                        except:
                            seat_element = self.driver.find_element(By.ID, f"seat-{seat}")
                    
                    if seat_element:
                        # 点击座位
                        seat_element.click()
                        time.sleep(1)
                        
                        # 查找并点击确认按钮
                        confirm_button = None
                        try:
                            confirm_button = self.driver.find_element(
                                By.XPATH, 
                                "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]"
                            )
                        except:
                            confirm_button = self.driver.find_element(
                                By.CSS_SELECTOR,
                                "button.confirm, button.submit, button[type='submit']"
                            )
                        
                        if confirm_button:
                            confirm_button.click()
                            time.sleep(2)
                            
                            # 检查是否预约成功
                            try:
                                success_msg = self.driver.find_element(
                                    By.XPATH,
                                    "//*[contains(text(), '成功') or contains(text(), '预约成功')]"
                                )
                                print(f"[{datetime.now()}] ✓ 成功预约{seat}号座位！")
                                success = True
                                break
                            except:
                                if "success" in self.driver.current_url.lower():
                                    print(f"[{datetime.now()}] ✓ 成功预约{seat}号座位！")
                                    success = True
                                    break
                        
                except Exception as e:
                    print(f"[{datetime.now()}] {seat}号座位预约失败: {e}")
                    continue
            
            if not success:
                print(f"[{datetime.now()}] ✗ 所有座位都预约失败")
                self.driver.save_screenshot(f"booking_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
                
            return success
                    
        except Exception as e:
            print(f"[{datetime.now()}] 预约过程出错: {e}")
            self.driver.save_screenshot(f"booking_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            return False
    
    def run(self):
        """执行完整的预约流程（立即执行）"""
        max_retries = 3  # 最大重试次数
        
        for attempt in range(max_retries):
            try:
                print(f"\n第{attempt + 1}次尝试...")
                
                # 初始化浏览器
                self.init_driver(headless=False)  # 调试时设为False，正式运行改为True
                
                # 登录
                if self.login():
                    # 预约座位
                    if self.book_seat(seat_number=143, backup_seat=144):
                        break  # 成功则退出循环
                else:
                    print(f"[{datetime.now()}] 登录失败，准备重试...")
                    
                # 如果失败且不是最后一次尝试，等待后重试
                if attempt < max_retries - 1:
                    print(f"[{datetime.now()}] 等待10秒后重试...")
                    time.sleep(10)
                    
            except Exception as e:
                print(f"[{datetime.now()}] 运行出错: {e}")
                if attempt < max_retries - 1:
                    print(f"[{datetime.now()}] 等待10秒后重试...")
                    time.sleep(10)
            
            finally:
                # 关闭浏览器
                if self.driver:
                    time.sleep(3)
                    self.driver.quit()
                    print(f"[{datetime.now()}] 浏览器已关闭")
    
    def run_with_preparation(self, seat_number=144, backup_seat=143):
        """提前准备并精确提交的执行流程"""
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                print(f"\n第{attempt + 1}次尝试...")
                
                # 1. 初始化浏览器
                self.init_driver(headless=False)  # 调试时设为False，正式运行可改为True
                
                # 2. 登录
                if not self.login():
                    print(f"[{datetime.now()}] 登录失败")
                    if attempt < max_retries - 1:
                        time.sleep(10)
                        continue
                    else:
                        break
                
                # 3. 选择座位（不提交）
                if not self.select_seat(seat_number=seat_number, backup_seat=backup_seat):
                    print(f"[{datetime.now()}] 选择座位失败")
                    if attempt < max_retries - 1:
                        time.sleep(10)
                        continue
                    else:
                        break
                
                # 5. 精确提交
                if self.submit_booking():
                    print(f"[{datetime.now()}] ✓ 任务完成！")
                    break
                else:
                    print(f"[{datetime.now()}] 提交失败")
                    if attempt < max_retries - 1:
                        print(f"[{datetime.now()}] 准备重试...")
                        time.sleep(5)
                    
            except Exception as e:
                print(f"[{datetime.now()}] 运行出错: {e}")
                if attempt < max_retries - 1:
                    time.sleep(10)
            
            finally:
                if self.driver:
                    time.sleep(3)
                    self.driver.quit()
                    print(f"[{datetime.now()}] 浏览器已关闭")

# ============ 定时任务部分 ============

def job():
    """定时执行的任务（立即执行模式）"""
    print("\n" + "="*50)
    print(f"[{datetime.now()}] 开始执行预约任务（立即执行模式）...")
    print("="*50)

    username, password = read_config('config.txt')
    if username is None or password is None:
       exit(1)
    
    booker = LibrarySeatBooker(
        username,  # 替换为你的学号
        password   # 替换为你的密码
    )
    booker.run()

def job_with_preparation():
    """定时执行的任务（提前准备模式）"""
    print("\n" + "="*50)
    print(f"[{datetime.now()}] 开始执行预约任务（提前准备模式）...")
    print("="*50)
    
    username, password = read_config('config.txt')
    if username is None or password is None:
       exit(1)
    
    booker = LibrarySeatBooker(
        username,  # 替换为你的学号
        password   # 替换为你的密码
    )
    booker.run_with_preparation()

# ============ 主程序 ============

if __name__ == "__main__":
    # 配置信息
    USERNAME, PASSWORD = read_config('config.txt')
    if USERNAME is None or PASSWORD is None:
       exit(1)
    
    print("="*60)
    print("图书馆座位预约系统 - 精确提交版")
    print("="*60)
    
    # 检查Selenium版本
    try:
        import selenium
        print(f"当前Selenium版本: {selenium.__version__}")
    except:
        pass
    
    # 选择运行模式
    # print("\n选择运行模式：")
    # print("1. 立即执行一次（测试-立即执行）")
    # print("2. 立即执行一次（测试-提前准备，等待到下一个7:00）")
    # print("3. 定时任务（每天7:00立即执行）")
    # print("4. 定时任务（每天6:58启动，7:00精确提交）⭐推荐")
    # mode = input("请输入(1/2/3/4): ")
    mode = "1"
    
    if mode == "1":
        # 方式1：立即执行一次（测试）
        booker = LibrarySeatBooker(USERNAME, PASSWORD)
        booker.run()
        
    elif mode == "2":
        # 方式2：立即执行一次，但会等待到下一个7:00才提交
        booker = LibrarySeatBooker(USERNAME, PASSWORD)
        booker.run_with_preparation(seat_number=143, backup_seat=144)
        
    elif mode == "3":
        # 方式3：设置定时任务（每天7:00立即执行）
        schedule.every().day.at("07:00").do(job)
        
        print(f"[{datetime.now()}] 定时任务已设置，每天7:00立即执行")
        print("程序将持续运行，按Ctrl+C退出...")
        
        while True:
            schedule.run_pending()
            time.sleep(60)  # 每分钟检查一次
            
    elif mode == "4":
        # 方式4：设置定时任务（每天6:58启动，7:00精确提交）⭐推荐
        schedule.every().day.at("06:58").do(job_with_preparation)
        # schedule.every().day.at("19:47").do(job_with_preparation)
        
        print(f"[{datetime.now()}] 定时任务已设置")
        print("每天6:58开始登录并选座，7:00:00精确提交")
        print("程序将持续运行，按Ctrl+C退出...")
        
        while True:
            schedule.run_pending()
            time.sleep(1)  # 每30秒检查一次
    else:
        print("无效的选择")

# ============ 备用方案：使用webdriver-manager ============
"""
如果上述代码无法运行，请尝试以下步骤：

1. 安装webdriver-manager：
   pip install webdriver-manager

2. 将init_driver方法替换为：

def init_driver(self, headless=False):
    from webdriver_manager.chrome import ChromeDriverManager
    from selenium.webdriver.chrome.service import Service
    
    options = webdriver.ChromeOptions()
    if headless:
        options.add_argument('--headless')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    service = Service(ChromeDriverManager().install())
    self.driver = webdriver.Chrome(service=service, options=options)
    self.driver.implicitly_wait(10)
    print(f"[{datetime.now()}] ✓ 浏览器启动成功（使用webdriver-manager）")
"""