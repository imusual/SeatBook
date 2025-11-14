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
import threading

# ============ 读取配置文件函数 ============
def read_config(filename='config.txt'):
    """从txt文件读取学号和密码"""
    try:
        if not os.path.exists(filename):
            print(f"错误:找不到配置文件 {filename}")
            print(f"请在程序同目录下创建 {filename} 文件")
            print("文件格式:")
            print("第一行:学号")
            print("第二行:密码")
            return None, None
        
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        lines = [line.strip() for line in lines if line.strip()]
        
        if len(lines) < 2:
            print(f"错误:{filename} 格式不正确")
            return None, None
        
        username = lines[0]
        password = lines[1]
        
        print(f"✓ 成功从 {filename} 读取配置")
        print(f"学号: {username}")
        print(f"密码: {'*' * len(password)}")
        
        return username, password
        
    except Exception as e:
        print(f"读取配置文件出错: {e}")
        return None, None


class LibrarySeatBooker:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.driver = None
        self.BOOKING_HOUR = 7
        self.BOOKING_MINUTE = 0
        self.confirm_button = None  # 保存确认按钮
        self.is_ready = False  # 是否准备就绪
        self.monitor_running = False  # 监控线程是否运行
        
    def init_driver(self, headless=False):
        """初始化浏览器"""
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument('--headless')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        # 禁用图片加载，加快速度
        prefs = {"profile.managed_default_content_settings.images": 2}
        options.add_experimental_option("prefs", prefs)
        
        def get_chromedriver_path():
            try:
                if platform.system() == "Windows":
                    result = subprocess.run(['where', 'chromedriver'], 
                                         capture_output=True, text=True)
                else:
                    result = subprocess.run(['which', 'chromedriver'], 
                                         capture_output=True, text=True)
                
                if result.returncode == 0:
                    path = result.stdout.strip().split('\n')[0]
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 找到ChromeDriver: {path}")
                    return path
            except:
                pass
            return None
        
        driver_initialized = False
        chrome_path = get_chromedriver_path()
        
        if chrome_path:
            try:
                service = Service(executable_path=chrome_path)
                self.driver = webdriver.Chrome(service=service, options=options)
                driver_initialized = True
            except Exception as e:
                print(f"方法1失败: {e}")
        
        if not driver_initialized:
            try:
                self.driver = webdriver.Chrome(options=options)
                driver_initialized = True
            except Exception as e:
                print(f"方法2失败: {e}")
        
        if not driver_initialized:
            try:
                service = Service()
                self.driver = webdriver.Chrome(service=service, options=options)
                driver_initialized = True
            except Exception as e:
                print(f"方法3失败: {e}")
        
        if driver_initialized:
            self.driver.implicitly_wait(5)  # 减少到5秒
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✓ 浏览器启动成功")
        else:
            raise Exception("无法启动Chrome浏览器")
        
    def login(self):
        """登录图书馆系统"""
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 开始登录...")
            
            self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/login")
            wait = WebDriverWait(self.driver, 15)
            
            username_input = wait.until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            password_input = self.driver.find_element(By.XPATH, "//input[@type='password']")
            
            username_input.clear()
            username_input.send_keys(self.username)
            password_input.clear()
            password_input.send_keys(self.password)
            
            login_button = self.driver.find_element(By.ID, "submitBtn")
            login_button.click()
            
            # 等待跳转
            time.sleep(2)
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✓ 登录成功!")
            return True
                
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 登录出错: {e}")
            return False
    
    def prepare_seat_selection(self, seat_number=144, backup_seat=143):
        """
        提前准备选座，完成所有步骤直到最后提交
        这是核心优化：在7:00之前就准备好一切
        """
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 🎯 开始预选座...")
            
            # 导航到预约页面
            self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/SeatScreening/1")
            time.sleep(0.8)
            
            wait = WebDriverWait(self.driver, 8)

            # 快速选择条件 - 减少所有等待时间
            try:
                tomorrow_btn = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '明天')]"))
                )
                tomorrow_btn.click()
                time.sleep(0.2)  # 从0.5秒减到0.2秒
            except Exception as e:  
                print(f"选择日期失败: {e}")

            try:
                area_btn = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '闵行校区')]"))
                )
                area_btn.click()
                time.sleep(0.2)
            except Exception as e:
                print(f"选择校区失败: {e}")
            
            try:
                floor_btn = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), '五楼平面')]"))
                )
                floor_btn.click()
                time.sleep(0.2)
            except Exception as e:
                print(f"选择楼层失败: {e}")
                
            try:
                area_ae = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), 'A-E') or contains(text(), 'A区-E区')]"))
                )
                area_ae.click()
                time.sleep(0.2)
            except Exception as e:
                print(f"选择区域失败: {e}")

            try:
                confirm_select = self.driver.find_element(
                    By.XPATH,
                    "//*[@id='SeatScreening']/div[3]/div[2]/div/div/div[2]/div[2]/div[2]/button"
                )
                confirm_select.click()
                time.sleep(0.5)
            except Exception as e:
                print(f"确认选择失败: {e}")
            
            # 切换到列表模式
            try:
                listmode = wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//*[@id='SeatScreening']/div[5]/div/div/div/div[1]/div[2]/div[1]/div[1]/div[2]"))
                )
                listmode.click()
                time.sleep(0.3)
            except Exception as e:
                print(f"切换列表失败: {e}")

            # 选择座位
            seat_selected = False
            for seat in [seat_number, backup_seat]:
                try:
                    seat_element = self.driver.find_element(
                        By.XPATH, 
                        f"//div[contains(@class, 'btn') and (text()='{seat}' or contains(text(), '{seat}'))]"
                    )
                    
                    if seat_element:
                        seat_element.click()
                        time.sleep(0.2)
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✓ 已选择 {seat} 号座位")
                        seat_selected = True
                        break
                        
                except Exception as e:
                    continue
            
            if not seat_selected:
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✗ 无法选择座位")
                return False

            # 定位确认按钮但不点击
            try:
                self.confirm_button = self.driver.find_element(
                    By.XPATH, 
                    "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]"
                )
            except:
                try:
                    self.confirm_button = self.driver.find_element(
                        By.XPATH,
                        "//button[contains(text(), '确认') or contains(text(), '提交') or contains(text(), '预约')]"
                    )
                except Exception as e:
                    print(f"找不到确认按钮: {e}")
                    return False
            
            if self.confirm_button:
                self.is_ready = True
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✓✓ 预选座完成，随时可以提交！")
                return True
            else:
                return False
                    
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 预选座出错: {e}")
            return False
    
    def page_monitor(self):
        """
        页面监控线程：持续检测页面是否刷新
        如果刷新则立即恢复
        """
        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 📡 启动页面监控...")
        
        while self.monitor_running:
            try:
                current_url = self.driver.current_url
                
                # 如果页面跳转了，立即恢复
                if "SeatScreening" not in current_url and self.is_ready:
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ⚠️ 检测到页面刷新！立即恢复...")
                    self.is_ready = False
                    
                    # 快速恢复
                    self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/SeatScreening/1")
                    time.sleep(0.5)
                    
                    # 重新准备选座
                    if self.prepare_seat_selection():
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✓ 页面已恢复并重新准备完成！")
                    else:
                        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✗ 恢复失败")
                
                time.sleep(0.5)  # 每0.5秒检查一次
                
            except Exception as e:
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 监控异常: {e}")
                time.sleep(1)
    
    def submit_at_exact_time(self):
        """在精确的时间点提交"""
        target_time = datetime.now().replace(
            hour=self.BOOKING_HOUR, 
            minute=self.BOOKING_MINUTE, 
            second=0, 
            microsecond=0
        )
        
        if target_time <= datetime.now():
            target_time += timedelta(days=1)
        
        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ⏰ 目标时间: {target_time.strftime('%H:%M:%S.000')}")
        
        # 精确等待
        while True:
            now = datetime.now()
            diff = (target_time - now).total_seconds()
            
            if diff <= 0:
                break
            elif diff < 0.1:  # 最后100毫秒，精确等待
                time.sleep(diff)
                break
            elif diff < 1:  # 最后1秒内，频繁检查
                time.sleep(0.01)
            else:
                time.sleep(0.1)
        
        # 执行提交
        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 🚀 提交！")
        return self.try_submit()
    
    def try_submit(self):
        """尝试提交预约"""
        try:
            if not self.is_ready or not self.confirm_button:
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ✗ 未准备好，无法提交")
                return False
            
            self.confirm_button.click()
            time.sleep(1.5)
            
            # 快速检查结果
            try:
                success_msg = self.driver.find_element(
                    By.XPATH,
                    "//*[contains(text(), '成功') or contains(text(), '预约成功')]"
                )
                print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 🎉🎉🎉 预约成功！🎉🎉🎉")
                return True
            except:
                if "success" in self.driver.current_url.lower():
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 🎉🎉🎉 预约成功！🎉🎉🎉")
                    return True
                else:
                    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ⚠️ 提交完成，结果未知")
                    return False
                    
        except Exception as e:
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 提交出错: {e}")
            return False
    
    def run_ultra_fast(self, seat_number=144, backup_seat=143):
        """极速版执行流程"""
        try:
            print(f"\n{'='*70}")
            print(f"🚀 图书馆座位预约系统 - 极速优化版 v4.0")
            print(f"{'='*70}")
            
            # 1. 初始化浏览器
            self.init_driver(headless=False)
            
            # 2. 登录
            if not self.login():
                print(f"登录失败")
                return False
            
            # 3. 计算等待时间
            now = datetime.now()
            target = now.replace(hour=self.BOOKING_HOUR, minute=self.BOOKING_MINUTE, 
                               second=0, microsecond=0)
            
            if target <= now:
                target += timedelta(days=1)
            
            # 在6:59:50开始准备（提前10秒）
            prepare_time = target - timedelta(seconds=10)
            wait_seconds = (prepare_time - now).total_seconds()
            
            if wait_seconds > 0:
                print(f"[{now.strftime('%H:%M:%S.%f')[:-3]}] 当前时间")
                print(f"[{prepare_time.strftime('%H:%M:%S.%f')[:-3]}] 准备时间")
                print(f"[{target.strftime('%H:%M:%S.%f')[:-3]}] 提交时间")
                print(f"\n等待 {wait_seconds:.1f} 秒后开始准备...")
                time.sleep(wait_seconds)
            
            # 4. 预选座（6:59:50执行）
            print(f"\n[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ━━━ 开始准备阶段 ━━━")
            if not self.prepare_seat_selection(seat_number, backup_seat):
                print("预选座失败")
                return False
            
            # 5. 启动页面监控线程
            self.monitor_running = True
            monitor_thread = threading.Thread(target=self.page_monitor, daemon=True)
            monitor_thread.start()
            
            # 6. 精确时间提交（7:00:00执行）
            print(f"\n[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] ━━━ 等待提交时间 ━━━")
            success = self.submit_at_exact_time()
            
            # 7. 如果失败，快速重试
            if not success:
                print(f"\n[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 首次提交未成功，开始快速重试...")
                
                for i in range(10):  # 最多重试10次
                    print(f"\n[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 第 {i+1} 次重试")
                    
                    # 检查页面状态
                    if "SeatScreening" not in self.driver.current_url:
                        print("页面已跳转，重新准备...")
                        if not self.prepare_seat_selection(seat_number, backup_seat):
                            time.sleep(0.5)
                            continue
                    
                    # 重新准备并提交
                    if not self.is_ready:
                        if not self.prepare_seat_selection(seat_number, backup_seat):
                            time.sleep(0.5)
                            continue
                    
                    if self.try_submit():
                        success = True
                        break
                    
                    time.sleep(0.5)  # 快速重试，只等0.5秒
            
            # 8. 停止监控
            self.monitor_running = False
            
            if success:
                print(f"\n{'='*70}")
                print(f"✓✓✓ 任务完成！✓✓✓")
                print(f"{'='*70}\n")
            else:
                print(f"\n{'='*70}")
                print(f"✗ 预约失败")
                print(f"{'='*70}\n")
            
            return success
                    
        except Exception as e:
            print(f"运行出错: {e}")
            return False
        
        finally:
            self.monitor_running = False
            if self.driver:
                time.sleep(3)
                self.driver.quit()
                print(f"浏览器已关闭")


# ============ 定时任务 ============

def job_ultra_fast():
    """极速版定时任务"""
    print("\n" + "="*70)
    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 开始执行预约任务")
    print("="*70)
    
    username, password = read_config('config.txt')
    if username is None or password is None:
        exit(1)
    
    booker = LibrarySeatBooker(username, password)
    booker.run_ultra_fast(seat_number=144, backup_seat=143)


# ============ 主程序 ============

if __name__ == "__main__":
    USERNAME, PASSWORD = read_config('config.txt')
    if USERNAME is None or PASSWORD is None:
        exit(1)
    
    print("="*70)
    print("🚀 图书馆座位预约系统 - 极速优化版 v4.0")
    print("="*70)
    print("\n✨ 核心优化:")
    print("• 提前准备：6:59:50完成选座，只等提交")
    print("• 守护监控：实时检测页面刷新，0.5秒内恢复")
    print("• 精准提交：7:00:00.000毫秒级精确提交")
    print("• 极速重试：失败后0.5秒立即重试")
    print("• 最小延迟：所有等待时间优化到极限")
    print("="*70)
    
    print("\n运行模式:")
    print("1. 立即测试")
    print("2. 定时任务(每天6:59:40启动)⭐推荐")
    
    mode = input("\n请输入(1/2): ").strip()
    
    if mode == "1":
        booker = LibrarySeatBooker(USERNAME, PASSWORD)
        booker.run_ultra_fast(seat_number=144, backup_seat=143)
        
    elif mode == "2":
        # 提前到6:59:40启动，留足时间
        schedule.every().day.at("06:59:40").do(job_ultra_fast)
        
        # print(f"\n✓ 定时任务已设置")
        # print("\n执行策略:")
        # print("  6:59:40 - 启动程序")
        # print("  6:59:42 - 完成登录")
        # print("  6:59:50 - 完成选座准备")
        # print("  6:59:50-7:00:00 - 页面守护监控")
        # print("  7:00:00.000 - 精准提交")
        # print("  7:00:00+ - 快速重试（如需要）")
        
        # print("\n✨ 核心优势:")
        # print("  ✓ 提前10秒完成所有准备")
        # print("  ✓ 后台监控自动应对刷新")
        # print("  ✓ 毫秒级精确提交")
        # print("  ✓ 0.5秒快速重试")
        
        print("\n程序将持续运行，按Ctrl+C退出...")
        
        while True:
            schedule.run_pending()
            time.sleep(1)
    else:
        print("无效的选择")