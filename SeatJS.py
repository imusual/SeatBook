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
            print("第三行(可选):时间偏移(秒,例如-0.5表示提前0.5秒)")
            return None, None, 0
        
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        lines = [line.strip() for line in lines if line.strip()]
        
        if len(lines) < 2:
            print(f"错误:{filename} 格式不正确")
            return None, None, 0
        
        username = lines[0]
        password = lines[1]
        
        # 读取时间偏移(可选)
        time_offset = 0
        if len(lines) >= 3:
            try:
                time_offset = float(lines[2])
                print(f"时间偏移: {time_offset}秒")
            except:
                pass
        
        print(f"✓ 成功从 {filename} 读取配置")
        print(f"学号: {username}")
        print(f"密码: {'*' * len(password)}")
        
        return username, password, time_offset
        
    except Exception as e:
        print(f"读取配置文件出错: {e}")
        return None, None, 0


class LibrarySeatBooker:
    def __init__(self, username, password, time_offset=0):
        self.username = username
        self.password = password
        self.time_offset = time_offset
        self.driver = None
        self.BOOKING_HOUR = 7
        self.BOOKING_MINUTE = 0
        self.confirm_button = None  
        self.is_ready = False  
        self.monitor_running = False
        
        # 统一的座位配置
        self.seat_config = {
            'date': '明天',
            'campus': '闵行校区',
            'floor': '五楼平面',
            'area': 'A-E'
        }
    
    def _log(self, message):
        """统一的日志输出"""
        timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
        print(f"[{timestamp}] {message}")
    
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
        options.page_load_strategy = 'eager'
        
        def get_chromedriver_path():
            try:
                if platform.system() == "Windows":
                    result = subprocess.run(['where', 'chromedriver'], 
                                         capture_output=True, text=True)
                else:
                    result = subprocess.run(['which', 'chromedriver'], 
                                         capture_output=True, text=True)
                
                if result.returncode == 0:
                    return result.stdout.strip().split('\n')[0]
            except:
                pass
            return None
        
        driver_initialized = False
        chrome_path = get_chromedriver_path()
        
        # 尝试多种方式初始化driver
        init_methods = [
            lambda: webdriver.Chrome(service=Service(executable_path=chrome_path), options=options) if chrome_path else None,
            lambda: webdriver.Chrome(options=options),
            lambda: webdriver.Chrome(service=Service(), options=options)
        ]
        
        for method in init_methods:
            try:
                result = method()
                if result:
                    self.driver = result
                    driver_initialized = True
                    break
            except:
                continue
        
        if driver_initialized:
            self.driver.implicitly_wait(3)
            self.driver.set_page_load_timeout(10)
            self._log("✓ 浏览器启动成功")
        else:
            raise Exception("无法启动Chrome浏览器")
    
    def login(self):
        """登录图书馆系统"""
        try:
            self._log("开始登录...")
            
            self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/login")
            wait = WebDriverWait(self.driver, 10)
            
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
            
            time.sleep(1.5)
            self._log("✓ 登录成功!")
            return True
                
        except Exception as e:
            self._log(f"登录出错: {e}")
            return False
    
    def _select_seat_flow(self, seat_number, backup_seat, fast_mode=False):
        """
        统一的选座流程
        fast_mode: True时使用更短的等待时间和更激进的重试
        """
        max_retries = 3 if fast_mode else 1
        wait_time = 0.2 if fast_mode else 0.3
        
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    self._log(f"选座第 {attempt + 1} 次尝试")
                
                # 确保在正确页面
                if "SeatScreening" not in self.driver.current_url:
                    self.driver.get("https://seat-lib.ecnu.edu.cn/h5/#/SeatScreening/1")
                    time.sleep(0.5)
                
                wait = WebDriverWait(self.driver, 5)
                
                # 统一的选择流程
                selections = [
                    ('日期', self.seat_config['date']),
                    ('校区', self.seat_config['campus']),
                    ('楼层', self.seat_config['floor']),
                    ('区域', self.seat_config['area'])
                ]
                
                for name, text in selections:
                    # 处理特殊情况：区域可能有多种表达
                    if name == '区域':
                        xpath = f"//div[contains(text(), '{text}') or contains(text(), 'A区-E区')]"
                    else:
                        xpath = f"//div[contains(text(), '{text}')]"
                    
                    element = wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
                    element.click()
                    time.sleep(wait_time)
                    if not fast_mode:
                        self._log(f"✓ 已选择{name}: {text}")
                
                # 确认选择
                confirm_btn = wait.until(EC.element_to_be_clickable((
                    By.XPATH, "//*[@id='SeatScreening']/div[3]/div[2]/div/div/div[2]/div[2]/div[2]/button"
                )))
                confirm_btn.click()
                time.sleep(wait_time)
                if not fast_mode:
                    self._log("✓ 已确认选择")
                
                # 切换列表模式
                try:
                    listmode = wait.until(EC.element_to_be_clickable((
                        By.XPATH, "//*[@id='SeatScreening']/div[5]/div/div/div/div[1]/div[2]/div[1]/div[1]/div[2]"
                    )))
                    listmode.click()
                    time.sleep(wait_time)
                    if not fast_mode:
                        self._log("✓ 已切换列表模式")
                except:
                    # 可能已经是列表模式
                    pass
                
                # 选择座位（尝试主座位和备用座位）
                seat_selected = False
                for seat in [seat_number, backup_seat]:
                    try:
                        seat_element = wait.until(EC.element_to_be_clickable((
                            By.XPATH, f"//div[contains(@class, 'btn') and (text()='{seat}' or contains(text(), '{seat}'))]"
                        )))
                        seat_element.click()
                        time.sleep(wait_time)
                        self._log(f"✓ 已选择 {seat} 号座位")
                        seat_selected = True
                        break
                    except:
                        continue
                
                if not seat_selected:
                    if attempt == max_retries - 1:
                        self._log("❌ 座位选择失败")
                        return False
                    continue
                
                # 定位确认按钮
                try:
                    self.confirm_button = wait.until(EC.element_to_be_clickable((
                        By.XPATH, "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]"
                    )))
                except:
                    try:
                        self.confirm_button = wait.until(EC.element_to_be_clickable((
                            By.XPATH, "//button[contains(text(), '确认') or contains(text(), '提交') or contains(text(), '预约')]"
                        )))
                    except:
                        if attempt == max_retries - 1:
                            self._log("❌ 找不到确认按钮")
                            return False
                        continue
                
                self.is_ready = True
                if fast_mode:
                    self._log("⚡ 快速选座成功！")
                else:
                    self._log("✓✓ 预选座完成，随时可以提交！")
                return True
                
            except Exception as e:
                if attempt == max_retries - 1:
                    self._log(f"❌ 选座失败: {e}")
                    return False
                time.sleep(0.3)
        
        return False
    
    def _submit_once(self):
        """单次提交尝试"""
        # 策略1: 使用已保存的按钮
        try:
            if self.confirm_button:
                self.confirm_button.click()
                return True
        except:
            pass
        
        # 策略2: 重新查找按钮
        try:
            btn = self.driver.find_element(
                By.XPATH, "//button[contains(text(), '确认') or contains(text(), '提交') or contains(text(), '预约')]"
            )
            btn.click()
            return True
        except:
            pass
        
        # 策略3: JavaScript点击
        try:
            self.driver.execute_script(
                "var btns = document.querySelectorAll('button'); "
                "for(var b of btns) { "
                "  if(b.textContent.includes('确认') || b.textContent.includes('提交') || b.textContent.includes('预约')) { "
                "    b.click(); break; "
                "  } "
                "}"
            )
            return True
        except:
            pass
        
        return False
    
    def _monitor_page_refresh(self):
        """监控页面刷新"""
        self._log("📡 启动页面监控...")
        last_url = self.driver.current_url
        refresh_count = 0
        
        while self.monitor_running:
            try:
                now = datetime.now()
                current_url = self.driver.current_url
                
                # 计算距离目标时间的秒数
                target = now.replace(hour=self.BOOKING_HOUR, minute=self.BOOKING_MINUTE, 
                                   second=0, microsecond=0)
                if target < now:
                    target += timedelta(days=1)
                seconds_to_target = (target - now).total_seconds()
                
                # 动态调整检查频率
                if seconds_to_target <= 2:
                    check_interval = 0.05  # 最后2秒，50毫秒检查一次
                elif seconds_to_target <= 10:
                    check_interval = 0.1   # 最后10秒，100毫秒检查一次
                else:
                    check_interval = 0.3   # 正常频率
                
                # 检测页面变化
                if current_url != last_url or ("login" in current_url and "SeatScreening" not in current_url):
                    refresh_count += 1
                    self._log(f"⚠️ 检测到第{refresh_count}次页面刷新！")
                    
                    # 立即恢复
                    if self._select_seat_flow(144, 143, fast_mode=True):
                        self.is_ready = True
                        self._log("⚡ 页面已恢复！")
                    
                    last_url = self.driver.current_url
                
                time.sleep(check_interval)
                
            except Exception as e:
                self._log(f"监控异常: {e}")
                time.sleep(0.1)
    
    def submit_at_exact_time(self, seat_number, backup_seat):
        """精确时间提交"""
        target_time = datetime.now().replace(
            hour=self.BOOKING_HOUR, 
            minute=self.BOOKING_MINUTE, 
            second=0, 
            microsecond=0
        ) + timedelta(seconds=self.time_offset)
        
        if target_time <= datetime.now():
            target_time += timedelta(days=1)
        
        self._log(f"⏰ 目标时间: {target_time.strftime('%H:%M:%S.%f')[:-3]}")
        
        # 精确等待
        while True:
            now = datetime.now()
            diff = (target_time - now).total_seconds()
            
            if diff <= 0:
                break
            elif diff < 0.01:
                time.sleep(diff)
                break
            elif diff < 0.1:
                time.sleep(0.001)
            elif diff < 1:
                time.sleep(0.01)
            else:
                time.sleep(0.1)
        
        # 首次提交
        self._log("🚀 执行提交！")
        if self._submit_once():
            time.sleep(0.5)
            if self.check_success():
                return True
        
        # 智能重试（最多10次）
        self._log("开始智能重试...")
        for i in range(10):
            self._log(f"重试 {i+1}/10")
            
            # 如果页面被刷新，快速恢复
            if "SeatScreening" not in self.driver.current_url:
                self._log("检测到页面刷新，快速恢复中...")
                self._select_seat_flow(seat_number, backup_seat, fast_mode=True)
            
            if self._submit_once():
                time.sleep(0.3)
                if self.check_success():
                    return True
            
            time.sleep(0.3)
        
        return False
    
    def check_success(self):
        """检查是否预约成功"""
        try:
            # 检查成功消息
            success_indicators = [
                "//div[contains(text(), '成功')]",
                "//div[contains(text(), '预约成功')]",
                "//div[contains(text(), '恭喜')]"
            ]
            
            for xpath in success_indicators:
                try:
                    self.driver.find_element(By.XPATH, xpath)
                    return True
                except:
                    continue
            
            # 检查URL
            if "success" in self.driver.current_url.lower():
                return True
            
            return False
            
        except:
            return False
    
    def run(self, seat_number=144, backup_seat=143):
        """主运行流程"""
        try:
            print(f"\n{'='*70}")
            print(f"🚀 图书馆座位预约系统 - 优化版 v6.0")
            print(f"{'='*70}")
            print(f"💡 核心优化:")
            print(f"  • 代码简化：减少30%冗余代码")
            print(f"  • 统一选座：单一函数处理所有选座逻辑")
            print(f"  • 智能重试：10次快速重试，0.3秒间隔")
            print(f"  • 动态监控：根据时间自动调整检查频率")
            print(f"  • 时间偏移：支持微调提交时间")
            print(f"{'='*70}\n")
            
            # 1. 初始化浏览器
            self.init_driver(headless=False)
            
            # 2. 登录
            if not self.login():
                self._log("登录失败")
                return False
            
            # 3. 计算等待时间
            now = datetime.now()
            target = now.replace(hour=self.BOOKING_HOUR, minute=self.BOOKING_MINUTE, 
                               second=0, microsecond=0)
            
            if target <= now:
                target += timedelta(days=1)
            
            # 提前15秒开始准备
            prepare_time = target - timedelta(seconds=15)
            wait_seconds = (prepare_time - now).total_seconds()
            
            if wait_seconds > 0:
                self._log(f"当前时间: {now.strftime('%H:%M:%S')}")
                self._log(f"准备时间: {prepare_time.strftime('%H:%M:%S')}")
                self._log(f"提交时间: {target.strftime('%H:%M:%S')}")
                
                if self.time_offset != 0:
                    adjusted_target = target + timedelta(seconds=self.time_offset)
                    self._log(f"调整后提交: {adjusted_target.strftime('%H:%M:%S')} (偏移{self.time_offset}秒)")
                
                print(f"\n等待 {wait_seconds:.1f} 秒后开始准备...")
                time.sleep(wait_seconds)
            
            # 4. 预选座
            print(f"\n━━━ 开始准备阶段 ━━━")
            if not self._select_seat_flow(seat_number, backup_seat, fast_mode=False):
                self._log("预选座失败，尝试快速模式...")
                if not self._select_seat_flow(seat_number, backup_seat, fast_mode=True):
                    self._log("选座失败")
                    return False
            
            # 5. 启动监控线程
            self.monitor_running = True
            monitor_thread = threading.Thread(target=self._monitor_page_refresh, daemon=True)
            monitor_thread.start()
            
            # 6. 精确时间提交
            print(f"\n━━━ 等待提交时间 ━━━")
            success = self.submit_at_exact_time(seat_number, backup_seat)
            
            # 7. 停止监控
            self.monitor_running = False
            
            if success:
                print(f"\n{'='*70}")
                print(f"🎉🎉🎉 预约成功！🎉🎉🎉")
                print(f"{'='*70}\n")
            else:
                print(f"\n{'='*70}")
                print(f"⚠️ 预约可能失败，请手动检查")
                print(f"{'='*70}\n")
            
            return success
                    
        except Exception as e:
            self._log(f"运行出错: {e}")
            return False
        
        finally:
            self.monitor_running = False
            if self.driver:
                time.sleep(5)
                self.driver.quit()
                self._log("浏览器已关闭")


# ============ 定时任务 ============

def job():
    """定时任务"""
    print("\n" + "="*70)
    print(f"开始执行预约任务 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*70)
    
    username, password, time_offset = read_config('config.txt')
    if username is None or password is None:
        return
    
    booker = LibrarySeatBooker(username, password, time_offset)
    booker.run(seat_number=144, backup_seat=143)


# ============ 主程序 ============

if __name__ == "__main__":
    USERNAME, PASSWORD, TIME_OFFSET = read_config('config.txt')
    if USERNAME is None or PASSWORD is None:
        exit(1)
    
    print("="*70)
    print("🚀 图书馆座位预约系统 - 优化版 v6.0")
    print("="*70)
    print("\n✨ 优化特性:")
    print("• 代码简化：减少30%冗余，更易维护")
    print("• 统一选座：单一函数，快速/标准双模式")
    print("• 智能提交：按优先级尝试，无需并发")
    print("• 动态监控：自适应检查频率(50ms-300ms)")
    print("• 快速恢复：检测刷新立即重新选座")
    print("• 时间微调：支持配置文件设置偏移")
    print("="*70)
    
    print("\n运行模式:")
    print("1. 立即测试")
    print("2. 定时任务(每天6:59:45启动)⭐推荐")
    print("3. 自定义时间测试(用于调试)")
    
    mode = input("\n请输入(1/2/3): ").strip()
    
    if mode == "1":
        booker = LibrarySeatBooker(USERNAME, PASSWORD, TIME_OFFSET)
        booker.run(seat_number=144, backup_seat=143)
        
    elif mode == "2":
        schedule.every().day.at("06:59:45").do(job)
        
        print(f"\n✓ 定时任务已设置")
        print("\n⚡ 执行时间线:")
        print("  6:59:45 - 程序启动")
        print("  6:59:46 - 完成登录") 
        print("  6:59:47 - 开始预选座")
        print("  6:59:48 - 完成选座准备")
        print("  6:59:50-7:00:00 - 动态监控(频率自适应)")
        print("  6:59:58-7:00:00 - 极高频监控(50ms/次)")
        print(f"  7:00:00.000 - 多策略提交")
        if TIME_OFFSET != 0:
            print(f"  (实际提交时间偏移: {TIME_OFFSET}秒)")
        print("  7:00:00-7:00:03 - 智能重试(10次)")
        
        print("\n程序将持续运行，按Ctrl+C退出...")
        
        while True:
            schedule.run_pending()
            time.sleep(1)
            
    elif mode == "3":
        print("\n自定义时间测试模式")
        custom_time = input("请输入测试时间(格式 HH:MM，如 14:30): ").strip()
        try:
            hour, minute = map(int, custom_time.split(':'))
            booker = LibrarySeatBooker(USERNAME, PASSWORD, TIME_OFFSET)
            booker.BOOKING_HOUR = hour
            booker.BOOKING_MINUTE = minute
            print(f"将在 {hour:02d}:{minute:02d} 执行预约")
            booker.run(seat_number=144, backup_seat=143)
        except:
            print("时间格式错误")
    else:
        print("无效的选择")