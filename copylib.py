#lib的copy版，增加硕士可以改刷新的问题
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import time
import schedule
from datetime import datetime, timedelta
import subprocess
import platform
import os
import logging

# ============ 配置日志系统 ============
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# ============ 配置常量 ============
class Config:
    # 网站配置
    LOGIN_URL = "https://seat-lib.ecnu.edu.cn/h5/#/login"
    BOOKING_URL = "https://seat-lib.ecnu.edu.cn/h5/#/SeatScreening/1"
    
    # 超时配置
    PAGE_LOAD_TIMEOUT = 30  # 页面加载超时（秒）
    ELEMENT_WAIT_TIMEOUT = 20  # 元素等待超时（秒）
    
    # 重试配置
    MAX_RETRIES = 3  # 最大重试次数
    RETRY_DELAY = 10  # 重试延迟（秒）
    TIME_NOT_READY_RETRIES = 5  # "未到时间"的重试次数
    TIME_NOT_READY_WAIT = 1  # "未到时间"重试间隔（秒）
    
    # 座位配置
    DEFAULT_SEAT = 133 #144
    BACKUP_SEAT = 134 #143
    
    # 提交时间配置
    SUBMIT_HOUR = 7
    SUBMIT_MINUTE = 0
    SUBMIT_SECOND = 0
    PREPARE_ADVANCE_MINUTES = 2  # 提前准备时间（分钟）


# ============ 读取配置文件函数 ============
def read_config(filename='config.txt'):
    """从txt文件读取学号和密码"""
    try:
        if not os.path.exists(filename):
            logger.error(f"找不到配置文件 {filename}")
            logger.info("请在程序同目录下创建 config.txt 文件")
            logger.info("文件格式：第一行=学号，第二行=密码")
            return None, None
        
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        lines = [line.strip() for line in lines if line.strip()]
        
        if len(lines) < 2:
            logger.error(f"{filename} 格式不正确，需要至少两行")
            return None, None
        
        username = lines[0]
        password = lines[1]
        
        # 验证配置
        if not username or not password:
            logger.error("学号或密码不能为空")
            return None, None
        
        logger.info(f"✓ 成功从 {filename} 读取配置")
        logger.info(f"学号: {username}")
        logger.info(f"密码: {'*' * len(password)}")
        
        return username, password
        
    except Exception as e:
        logger.error(f"读取配置文件出错: {e}")
        return None, None


class LibrarySeatBooker:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.driver = None
        self.wait = None  # WebDriverWait对象
        
    def init_driver(self, headless=False):
        """初始化浏览器"""
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument('--headless')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        
        # 设置页面加载策略
        options.page_load_strategy = 'normal'
        
        driver_initialized = False
        
        # 方法1：尝试自动管理（Selenium 4.6+）
        try:
            self.driver = webdriver.Chrome(options=options)
            driver_initialized = True
            logger.info("✓ 使用Selenium自动管理启动浏览器成功")
        except Exception as e:
            logger.warning(f"自动管理方式失败: {e}")
        
        # 方法2：尝试使用系统路径
        if not driver_initialized:
            try:
                chrome_path = self._get_chromedriver_path()
                if chrome_path:
                    service = Service(executable_path=chrome_path)
                    self.driver = webdriver.Chrome(service=service, options=options)
                    driver_initialized = True
                    logger.info("✓ 使用指定路径启动浏览器成功")
            except Exception as e:
                logger.warning(f"指定路径方式失败: {e}")
        
        if not driver_initialized:
            error_msg = """
            ✗ 浏览器启动失败！建议解决方案：
            1. 安装webdriver-manager: pip install webdriver-manager
            2. 确保Chrome浏览器已安装且版本匹配
            3. 检查Selenium版本: pip install selenium==4.9.0
            """
            logger.error(error_msg)
            raise WebDriverException("无法启动Chrome浏览器")
        
        # 设置超时
        self.driver.set_page_load_timeout(Config.PAGE_LOAD_TIMEOUT)
        self.driver.implicitly_wait(10)
        
        # 初始化WebDriverWait
        self.wait = WebDriverWait(self.driver, Config.ELEMENT_WAIT_TIMEOUT)
        
        logger.info("✓ 浏览器启动成功")
        return True
    
    def _get_chromedriver_path(self):
        """获取chromedriver路径"""
        try:
            if platform.system() == "Windows":
                result = subprocess.run(['where', 'chromedriver'], 
                                     capture_output=True, text=True, timeout=5)
            else:
                result = subprocess.run(['which', 'chromedriver'], 
                                     capture_output=True, text=True, timeout=5)
            
            if result.returncode == 0:
                path = result.stdout.strip().split('\n')[0]
                logger.info(f"找到ChromeDriver: {path}")
                return path
        except:
            pass
        return None
    
    def _safe_click(self, element, element_name="元素"):
        """安全点击元素"""
        try:
            # 等待元素可点击
            self.wait.until(EC.element_to_be_clickable(element))
            element.click()
            logger.info(f"✓ 成功点击 {element_name}")
            return True
        except Exception as e:
            logger.warning(f"点击 {element_name} 失败: {e}")
            return False
    
    def _wait_for_element(self, by, value, timeout=None, element_name="元素"):
        """等待元素出现"""
        try:
            if timeout is None:
                timeout = Config.ELEMENT_WAIT_TIMEOUT
            wait = WebDriverWait(self.driver, timeout)
            element = wait.until(EC.presence_of_element_located((by, value)))
            logger.debug(f"✓ 找到 {element_name}")
            return element
        except TimeoutException:
            logger.warning(f"等待 {element_name} 超时")
            return None
    
    def _wait_for_clickable(self, by, value, timeout=None, element_name="元素"):
        """等待元素可点击"""
        try:
            if timeout is None:
                timeout = Config.ELEMENT_WAIT_TIMEOUT
            wait = WebDriverWait(self.driver, timeout)
            element = wait.until(EC.element_to_be_clickable((by, value)))
            logger.debug(f"✓ {element_name} 可点击")
            return element
        except TimeoutException:
            logger.warning(f"等待 {element_name} 可点击超时")
            return None
    
    def login(self):
        """登录图书馆系统"""
        try:
            logger.info("开始登录...")
            
            # 访问登录页面
            try:
                self.driver.get(Config.LOGIN_URL)
            except TimeoutException:
                logger.error("访问登录页面超时")
                return False
            
            # 等待用户名输入框
            username_input = self._wait_for_element(
                By.NAME, "username", element_name="用户名输入框"
            )
            if not username_input:
                return False
            
            # 查找密码输入框
            password_input = self._wait_for_element(
                By.XPATH, "//input[@type='password']", element_name="密码输入框"
            )
            if not password_input:
                return False
            
            # 输入账号密码
            try:
                username_input.clear()
                username_input.send_keys(self.username)
                password_input.clear()
                password_input.send_keys(self.password)
                logger.info("✓ 账号密码已输入")
            except Exception as e:
                logger.error(f"输入账号密码失败: {e}")
                return False
            
            # 查找并点击登录按钮
            login_button = self._wait_for_clickable(
                By.ID, "submitBtn", element_name="登录按钮"
            )
            if not login_button:
                return False
            
            login_button.click()
            logger.info("✓ 已点击登录按钮")
            
            # 等待登录成功（检查URL变化）
            start_time = time.time()
            timeout = 15
            while time.time() - start_time < timeout:
                if "login" not in self.driver.current_url.lower():
                    # 再等待1秒确保页面稳定
                    time.sleep(1)
                    logger.info("✓ 登录成功！")
                    return True
                time.sleep(0.5)
            
            # 超时仍在登录页面
            logger.error("登录超时，可能账号密码错误")
            self._save_screenshot("login_timeout")
            return False
                
        except Exception as e:
            logger.error(f"登录出错: {e}")
            self._save_screenshot("login_error")
            return False
    
    def _navigate_to_booking_page(self):
        """导航到预约页面并进行基础选择 - 增强版（确保页面完全加载）"""
        try:
            logger.info("导航到预约页面...")
            
            # 访问预约页面
            try:
                self.driver.get(Config.BOOKING_URL)
                logger.info("✓ 页面URL已加载")
            except TimeoutException:
                logger.error("访问预约页面超时")
                return False
            
            # ===== 关键：等待页面完全加载 =====
            # 尝试多次确保页面加载
            max_page_load_attempts = 3
            page_loaded = False
            
            for attempt in range(max_page_load_attempts):
                if attempt > 0:
                    logger.info(f"页面加载尝试 {attempt + 1}/{max_page_load_attempts}")
                    self.driver.refresh()
                    time.sleep(2)
                
                # 等待页面基础元素加载（等待更长时间）
                time.sleep(3)  # 基础等待3秒
                
                # 检查关键元素是否存在（"明天"按钮）
                try:
                    # 尝试找"明天"按钮，这是判断页面是否加载完成的关键
                    tomorrow_check = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, "//div[contains(text(), '明天')]"))
                    )
                    if tomorrow_check:
                        logger.info("✓ 页面完全加载（检测到'明天'选项）")
                        page_loaded = True
                        break
                except TimeoutException:
                    logger.warning(f"⚠️ 页面未完全加载（找不到'明天'选项），尝试 {attempt + 1}/{max_page_load_attempts}")
                    continue
            
            if not page_loaded:
                logger.error("❌ 页面始终无法完全加载")
                self._save_screenshot("page_load_failed")
                return False
            
            # 再等待一下确保其他元素也加载了
            time.sleep(1)
            
            # ===== 以下是选择操作 =====
            
            # 选择明天
            tomorrow_btn = self._wait_for_clickable(
                By.XPATH, "//div[contains(text(), '明天')]",
                timeout=10, element_name="明天按钮"
            )
            if tomorrow_btn and self._safe_click(tomorrow_btn, "明天"):
                time.sleep(1)
            else:
                logger.warning("未能选择明天，继续尝试...")
            
            # 选择闵行校区
            area_btn = self._wait_for_clickable(
                By.XPATH, "//div[contains(text(), '闵行校区')]",
                timeout=10, element_name="闵行校区"
            )
            if area_btn and self._safe_click(area_btn, "闵行校区"):
                time.sleep(1)
            else:
                logger.warning("未能选择闵行校区，继续尝试...")
            
            # 选择五楼
            floor_btn = self._wait_for_clickable(
                By.XPATH, "//div[contains(text(), '五楼平面')]",
                timeout=10, element_name="五楼"
            )
            if floor_btn and self._safe_click(floor_btn, "五楼"):
                time.sleep(1)
            else:
                logger.warning("未能选择五楼，继续尝试...")
            
            # 选择A-E区域
            area_ae_btn = self._wait_for_clickable(
                By.XPATH, "//div[contains(text(), 'A-E') or contains(text(), 'A区-E区')]",
                timeout=10, element_name="A-E区域"
            )
            if area_ae_btn and self._safe_click(area_ae_btn, "A-E区域"):
                time.sleep(1)
            else:
                logger.warning("未能选择A-E区域，继续尝试...")
            
            # 确认选择
            confirm_btn = self._wait_for_clickable(
                By.XPATH, "//*[@id='SeatScreening']/div[3]/div[2]/div/div/div[2]/div[2]/div[2]/button",
                timeout=10, element_name="确认选择按钮"
            )
            if confirm_btn and self._safe_click(confirm_btn, "确认选择"):
                time.sleep(2)  # 等待座位图加载
            else:
                logger.warning("未找到确认选择按钮，继续尝试...")
            
            # 切换到列表模式
            list_mode_btn = self._wait_for_clickable(
                By.XPATH, "//*[@id='SeatScreening']/div[5]/div/div/div/div[1]/div[2]/div[1]/div[1]/div[2]",
                timeout=10, element_name="列表模式"
            )
            if list_mode_btn and self._safe_click(list_mode_btn, "列表模式"):
                time.sleep(1)
                logger.info("✓ 已切换到列表模式")
            else:
                logger.warning("未能切换到列表模式，但继续执行...")
            
            logger.info("✓ 页面导航完成")
            return True
            
        except Exception as e:
            logger.error(f"导航到预约页面出错: {e}")
            self._save_screenshot("navigation_error")
            return False
    
    def select_seat(self, seat_number=None, backup_seat=None):
        """选择座位但不提交"""
        if seat_number is None:
            seat_number = Config.DEFAULT_SEAT
        if backup_seat is None:
            backup_seat = Config.BACKUP_SEAT
        
        try:
            logger.info("开始选择座位...")
            
            # 先导航到预约页面
            if not self._navigate_to_booking_page():
                return False
            
            # 尝试选择座位
            for seat in [seat_number, backup_seat]:
                try:
                    logger.info(f"尝试选择 {seat} 号座位...")
                    
                    # 多种定位方式尝试
                    seat_element = None
                    
                    # 方式1：通过文本内容定位
                    try:
                        seat_element = self._wait_for_clickable(
                            By.XPATH,
                            f"//div[contains(@class, 'btn') and normalize-space(text())='{seat}']",
                            timeout=5,
                            element_name=f"{seat}号座位"
                        )
                    except:
                        pass
                    
                    # 方式2：模糊匹配
                    if not seat_element:
                        try:
                            seat_element = self._wait_for_clickable(
                                By.XPATH,
                                f"//div[contains(text(), '{seat}') and contains(@class, 'btn')]",
                                timeout=5,
                                element_name=f"{seat}号座位"
                            )
                        except:
                            pass
                    
                    if seat_element:
                        # 检查座位状态（如果可能）
                        try:
                            seat_class = seat_element.get_attribute("class")
                            if "disabled" in seat_class or "occupied" in seat_class:
                                logger.warning(f"{seat}号座位不可用，尝试下一个")
                                continue
                        except:
                            pass  # 无法获取状态，继续尝试点击
                        
                        # 点击座位
                        if self._safe_click(seat_element, f"{seat}号座位"):
                            time.sleep(1)
                            logger.info(f"✓ 已选择{seat}号座位，等待提交...")
                            return True
                    else:
                        logger.warning(f"未找到{seat}号座位")
                        
                except Exception as e:
                    logger.warning(f"选择{seat}号座位失败: {e}")
                    continue
            
            logger.error("所有座位都无法选择")
            self._save_screenshot("select_failed")
            return False
                    
        except Exception as e:
            logger.error(f"选择座位出错: {e}")
            self._save_screenshot("select_error")
            return False
    
    def _find_confirm_button(self):
        """查找确认按钮（提取为独立方法）"""
        confirm_button = None
        
        # 方式1：通过XPath
        try:
            confirm_button = self._wait_for_clickable(
                By.XPATH,
                "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]",
                timeout=3,
                element_name="立即预约按钮"
            )
        except:
            pass
        
        # 方式2：通过文本内容
        if not confirm_button:
            try:
                confirm_button = self._wait_for_clickable(
                    By.XPATH,
                    "//button[contains(text(), '确认') or contains(text(), '立即预约')]",
                    timeout=2,
                    element_name="确认按钮"
                )
            except:
                pass
        
        return confirm_button
    
    def submit_booking(self, backup_seat=None):
        """提交预约 - 智能处理不同类型的弹窗
        
        改进：
        1. 区分"未到时间"和"座位被占"两种弹窗
        2. 未到时间 → 等待后重试主座位
        3. 座位被占 → 立即切换备用座位
        
        Args:
            backup_seat: 备用座位号
        """
        if backup_seat is None:
            backup_seat = Config.BACKUP_SEAT
        
        try:
            logger.info("="*60)
            logger.info("准备提交预约...")
            logger.info("="*60)
            
            # 查找确认按钮
            confirm_button = self._find_confirm_button()
            if not confirm_button:
                logger.error("❌ 未找到确认按钮")
                self._save_screenshot("no_confirm_button")
                return False
            
            # ==========================================
            # 关键部分：等待到精确时间并立即提交
            # ==========================================
            logger.info("⏰ 等待到目标时间...")
            self._wait_until_exact_time()
            
            # 立即点击！
            logger.info("🚀 到达目标时间，立即提交！")
            confirm_button.click()
            
            # 快速检测结果（只等0.5秒）
            time.sleep(0.5)
            
            # ==========================================
            # 检测弹窗类型
            # ==========================================
            popup_type = self._check_and_handle_popup(timeout=0.5)
            
            # ========== 关键：根据弹窗类型采取不同策略 ==========
            
            if popup_type == "time_not_ready":
                # 情况1：时间提前了，未到预约时间
                logger.warning("⚠️ 未到预约时间，等待后重试主座位...")
                
                # 重试主座位（最多5次，每次间隔1秒）
                for retry in range(Config.TIME_NOT_READY_RETRIES):
                    logger.info(f"⏳ 等待{Config.TIME_NOT_READY_WAIT}秒后重试主座位 ({retry+1}/{Config.TIME_NOT_READY_RETRIES})...")
                    time.sleep(Config.TIME_NOT_READY_WAIT)
                    
                    # 重新查找确认按钮（可能页面有变化）
                    confirm_button = self._find_confirm_button()
                    if not confirm_button:
                        logger.warning("未找到确认按钮，跳过本次重试")
                        continue
                    
                    # 点击提交
                    confirm_button.click()
                    time.sleep(0.5)
                    
                    # 再次检测
                    popup_type = self._check_and_handle_popup(timeout=0.5)
                    
                    if popup_type == "time_not_ready":
                        # 还是未到时间，继续重试
                        continue
                    elif popup_type == "seat_taken":
                        # 时间到了但座位被占，切换备用座位
                        logger.warning("⚠️ 主座位被占，切换备用座位！")
                        return self._try_backup_seat(backup_seat)
                    elif popup_type is None:
                        # 没有弹窗，检查是否成功
                        if self._check_booking_success():
                            logger.info("✅ 主座位预约成功！")
                            return True
                        else:
                            # 不确定状态，尝试备用座位
                            logger.warning("⚠️ 状态不确定，尝试备用座位...")
                            return self._try_backup_seat(backup_seat)
                
                # 重试多次仍未到时间，可能系统有问题
                logger.error("❌ 多次重试仍显示未到时间，可能系统时间有问题")
                return False
                
            elif popup_type == "seat_taken":
                # 情况2：时间推后了，主座位被抢
                logger.warning("⚠️ 主座位被占，立即尝试备用座位！")
                return self._try_backup_seat(backup_seat)
                
            else:
                # 没有弹窗，检查是否成功
                if self._check_booking_success():
                    logger.info("✅ 主座位预约成功！")
                    return True
                else:
                    # 不确定状态，谨慎起见尝试备用座位
                    logger.warning("⚠️ 未检测到明确结果，尝试备用座位...")
                    return self._try_backup_seat(backup_seat)
                    
        except Exception as e:
            logger.error(f"❌ 提交预约出错: {e}")
            self._save_screenshot("submit_error")
            return False
    
    def _try_backup_seat(self, backup_seat):
        """尝试预约备用座位
        
        Args:
            backup_seat: 备用座位号
            
        Returns:
            True: 预约成功
            False: 预约失败
        """
        logger.info(f"🔄 开始尝试备用座位 {backup_seat}...")
        
        if self._quick_select_seat(backup_seat):
            if self._quick_submit():
                time.sleep(0.5)
                
                # 检查备用座位结果
                popup_type = self._check_and_handle_popup(timeout=0.5)
                
                if popup_type is None and self._check_booking_success():
                    logger.info(f"✅ 备用座位 {backup_seat} 预约成功！")
                    return True
                else:
                    logger.error(f"❌ 备用座位 {backup_seat} 也失败了")
                    self._save_screenshot("backup_failed")
                    return False
            else:
                logger.error("❌ 无法提交备用座位")
                return False
        else:
            logger.error(f"❌ 无法选择备用座位 {backup_seat}")
            return False
    
    def _check_booking_success(self):
        """快速检查预约是否成功
        
        Returns:
            True: 成功
            False: 失败或不确定
        """
        try:
            # 方式1：查找成功提示文字
            try:
                success_element = WebDriverWait(self.driver, 2).until(
                    EC.presence_of_element_located((
                        By.XPATH,
                        "//*[contains(text(), '成功') or contains(text(), '预约成功')]"
                    ))
                )
                if success_element:
                    logger.info("✓ 检测到成功提示")
                    return True
            except:
                pass
            
            # 方式2：检查URL变化
            current_url = self.driver.current_url.lower()
            if "success" in current_url:
                logger.info("✓ URL显示成功")
                return True
            
            # 方式3：检查是否跳转离开了预约页面
            if "seatscreening" not in current_url:
                logger.info("✓ 已跳转到其他页面（可能成功）")
                return True
            
            return False
            
        except Exception as e:
            logger.debug(f"检查成功状态出错: {e}")
            return False
    
    def _wait_until_exact_time(self, 
                               target_hour=None, 
                               target_minute=None, 
                               target_second=None):
        """等待到精确时间 - 改进版"""
        if target_hour is None:
            target_hour = Config.SUBMIT_HOUR
        if target_minute is None:
            target_minute = Config.SUBMIT_MINUTE
        if target_second is None:
            target_second = Config.SUBMIT_SECOND
        
        now = datetime.now()
        target = now.replace(
            hour=target_hour, 
            minute=target_minute, 
            second=target_second, 
            microsecond=0
        )
        
        # 如果目标时间已过，设置为明天
        if target <= now:
            target += timedelta(days=1)
        
        wait_seconds = (target - now).total_seconds()
        
        logger.info(f"当前时间: {now.strftime('%H:%M:%S.%f')[:-3]}")
        logger.info(f"目标时间: {target.strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"需等待: {wait_seconds:.2f} 秒")
        
        # 粗等待（提前0.5秒）
        if wait_seconds > 0.5:
            time.sleep(wait_seconds - 0.5)
        
        # 精确等待 - 改进算法
        # 使用忙等待来提高精度
        while True:
            now = datetime.now()
            if now >= target:
                break
            remaining = (target - now).total_seconds()
            if remaining > 0.01:  # 超过10ms用sleep
                time.sleep(min(remaining * 0.5, 0.01))
            # 最后10ms用忙等待
    
    def _check_and_handle_popup(self, timeout=0.5):
        """快速检测并处理弹窗 - 返回弹窗类型（改进版）
        
        Args:
            timeout: 检测超时时间（秒）
            
        Returns:
            "time_not_ready": 未到预约时间
            "seat_taken": 座位被占用/已有预约
            None: 没有弹窗
        """
        try:
            # 定义不同类型的弹窗文本
            time_not_ready_texts = [
                "未到预约时间",
                "不在预约时间",
                "预约时间未到"
            ]
            
            seat_taken_texts = [
                "座位已被占用",
                "座位已被预约",
                "已存在座位预约",
                "不可重复预约",
                "预约失败",
                "系统繁忙",
                "请稍后再试"
            ]
            
            wait = WebDriverWait(self.driver, timeout)
            
            # 先检查是否是"未到时间"类型
            for text in time_not_ready_texts:
                try:
                    popup = wait.until(
                        EC.presence_of_element_located((By.XPATH, f"//*[contains(text(), '{text}')]"))
                    )
                    if popup:
                        logger.warning(f"⚠️ 检测到弹窗: {text} (类型: 时间未到)")
                        time.sleep(0.2)
                        self._click_popup_confirm_button()
                        return "time_not_ready"
                except:
                    continue
            
            # 再检查是否是"座位被占"类型
            for text in seat_taken_texts:
                try:
                    popup = wait.until(
                        EC.presence_of_element_located((By.XPATH, f"//*[contains(text(), '{text}')]"))
                    )
                    if popup:
                        logger.warning(f"⚠️ 检测到弹窗: {text} (类型: 座位被占)")
                        time.sleep(0.2)
                        self._click_popup_confirm_button()
                        return "seat_taken"
                except:
                    continue
            
            # 方式3：通过Vant UI的弹窗标题
            try:
                popup = wait.until(
                    EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'block_header')]"))
                )
                if popup:
                    logger.warning(f"⚠️ 检测到Vant UI弹窗（无法确定类型）")
                    time.sleep(0.2)
                    self._click_popup_confirm_button()
                    return "seat_taken"  # 默认当作座位问题处理
            except:
                pass
            
            # 方式4：检测是否有Vant按钮（说明有弹窗）
            try:
                popup_button = wait.until(
                    EC.presence_of_element_located((By.XPATH, "//button[contains(@class, 'van-button')]"))
                )
                if popup_button and popup_button.is_displayed():
                    logger.warning(f"⚠️ 检测到弹窗（通过按钮判断，无法确定类型）")
                    time.sleep(0.2)
                    self._click_popup_confirm_button()
                    return "seat_taken"  # 默认当作座位问题处理
            except:
                pass
            
            return None
            
        except Exception as e:
            logger.debug(f"弹窗检测: {e}")
            return None
    
    def _click_popup_confirm_button(self):
        """快速点击弹窗的确认按钮 - 支持Vant UI + JavaScript强制点击"""
        try:
            # 等待一下确保弹窗完全显示
            time.sleep(0.3)
            
            # 针对Vant UI的按钮定位（优先级最高）
            vant_selectors = [
                # 方式1：通过Vant按钮的class和文字组合（最准确）
                "//button[contains(@class, 'van-button')]//span[contains(@class, 'van-button__text') and contains(text(), '确认')]",
                # 方式2：通过Vant按钮的class
                "//button[contains(@class, 'van-button') and contains(@class, 'van-button--primary')]",
                # 方式3：通过完整class匹配
                "//button[contains(@class, 'van-button van-button--primary')]",
                # 方式4：直接找包含"确认"文字的span的父button
                "//span[contains(text(), '确认')]/ancestor::button",
                # 方式5：通过btn btns class
                "//button[contains(@class, 'btn') and contains(@class, 'btns')]",
            ]
            
            # 尝试Vant UI的定位方式
            for i, selector in enumerate(vant_selectors, 1):
                try:
                    logger.debug(f"尝试Vant UI定位方式 {i}")
                    button = WebDriverWait(self.driver, 0.8).until(
                        EC.presence_of_element_located((By.XPATH, selector))
                    )
                    if button:
                        # 尝试普通点击
                        try:
                            button.click()
                            logger.info(f"✓ 已点击弹窗确认按钮（Vant UI 方式{i}）")
                            time.sleep(0.3)
                            return True
                        except:
                            # 如果普通点击失败，尝试JavaScript点击
                            logger.debug("普通点击失败，尝试JavaScript点击")
                            self.driver.execute_script("arguments[0].click();", button)
                            logger.info(f"✓ 已点击弹窗确认按钮（JavaScript 方式{i}）")
                            time.sleep(0.3)
                            return True
                except:
                    continue
            
            # 通用的确认按钮定位（备用）
            general_selectors = [
                "//button[contains(text(), '确认')]",
                "//button[contains(text(), '确定')]",
                "//button[contains(text(), 'OK')]",
                "//button[contains(@class, 'confirm')]",
                "//div[contains(@class, 'button') and contains(text(), '确认')]",
                "//a[contains(text(), '确认')]"
            ]
            
            for selector in general_selectors:
                try:
                    button = WebDriverWait(self.driver, 0.5).until(
                        EC.presence_of_element_located((By.XPATH, selector))
                    )
                    if button:
                        try:
                            button.click()
                            logger.info("✓ 已点击弹窗确认按钮")
                            time.sleep(0.3)
                            return True
                        except:
                            self.driver.execute_script("arguments[0].click();", button)
                            logger.info("✓ 已点击弹窗确认按钮（JavaScript）")
                            time.sleep(0.3)
                            return True
                except:
                    continue
            
            logger.warning("未找到确认按钮，尝试ESC键")
            # 尝试按ESC键关闭弹窗
            self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
            time.sleep(0.3)
            return True
            
        except Exception as e:
            logger.warning(f"点击确认按钮失败: {e}")
            return False
    
    def _quick_select_seat(self, seat_number):
        """快速选择座位 - 绕过遮挡版"""
        try:
            logger.info(f"🚀 快速选择 {seat_number} 号座位...")
            
            # ===== 改进1：只检查存在性，不检查可点击性 =====
            seat_element = None
            
            # 方式1：精确匹配
            try:
                seat_element = WebDriverWait(self.driver, 2).until(
                    EC.presence_of_element_located((  # ← 改用 presence（只检查存在）
                        By.XPATH,
                        f"//div[contains(@class, 'btn') and normalize-space(text())='{seat_number}']"
                    ))
                )
            except:
                # 方式2：模糊匹配
                try:
                    seat_element = WebDriverWait(self.driver, 1).until(
                        EC.presence_of_element_located((  # ← 改用 presence
                            By.XPATH,
                            f"//div[contains(text(), '{seat_number}') and contains(@class, 'btn')]"
                        ))
                    )
                except:
                    logger.warning(f"未找到 {seat_number} 号座位")
                    return False
            
            if not seat_element:
                logger.warning(f"未找到 {seat_number} 号座位")
                return False
            
            # ===== 改进2：用纯 JavaScript 强制点击 =====
            success = self.driver.execute_script("""
                var element = arguments[0];
                
                // 步骤1：强制移除所有遮罩层
                var overlays = document.querySelectorAll(
                    '.van-overlay, .overlay, .mask, .section, ' +
                    '[class*="overlay"], [class*="mask"], [class*="section"]'
                );
                overlays.forEach(function(overlay) {
                    // 检查是否是遮罩层（通常position是fixed或absolute）
                    var style = window.getComputedStyle(overlay);
                    if (style.position === 'fixed' || style.position === 'absolute') {
                        overlay.remove();  // 彻底删除
                    }
                });
                
                // 步骤2：确保目标元素可见且在最上层
                element.style.zIndex = '999999';
                element.style.position = 'relative';
                
                // 步骤3：滚动到元素位置
                element.scrollIntoView({behavior: 'instant', block: 'center'});
                
                // 步骤4：模拟真实的鼠标事件（关键！）
                var rect = element.getBoundingClientRect();
                var x = rect.left + rect.width / 2;
                var y = rect.top + rect.height / 2;
                
                // 按顺序触发事件（模拟真实点击流程）
                ['mousedown', 'mouseup', 'click'].forEach(function(eventType) {
                    var event = new MouseEvent(eventType, {
                        view: window,
                        bubbles: true,      // 事件冒泡
                        cancelable: true,   // 可取消
                        clientX: x,
                        clientY: y
                    });
                    element.dispatchEvent(event);
                });
                
                // 步骤5：兼容性保障（某些框架需要原生点击）
                if (typeof element.click === 'function') {
                    element.click();
                }
                
                return true;
            """, seat_element)
            
            if success:
                logger.info(f"✓ 已选择 {seat_number} 号座位（JS强制点击）")
                time.sleep(0.2)
                return True
            else:
                logger.warning("JavaScript执行失败")
                return False
            
        except Exception as e:
            logger.warning(f"快速选座失败: {e}")
            return False

    def _quick_submit(self):
        """快速提交 - 绕过遮挡版"""
        try:
            confirm_button = self._find_confirm_button()
            
            if not confirm_button:
                logger.warning("未找到确认按钮")
                return False
            
            # ===== 用相同的 JavaScript 强制点击 =====
            success = self.driver.execute_script("""
                var button = arguments[0];
                
                // 移除遮罩
                document.querySelectorAll('.van-overlay, .overlay, .mask, .section').forEach(function(el) {
                    var style = window.getComputedStyle(el);
                    if (style.position === 'fixed' || style.position === 'absolute') {
                        el.remove();
                    }
                });
                
                // 确保按钮可见
                button.style.zIndex = '999999';
                button.style.position = 'relative';
                
                // 模拟鼠标事件
                var rect = button.getBoundingClientRect();
                ['mousedown', 'mouseup', 'click'].forEach(function(type) {
                    var event = new MouseEvent(type, {
                        view: window,
                        bubbles: true,
                        cancelable: true,
                        clientX: rect.left + rect.width / 2,
                        clientY: rect.top + rect.height / 2
                    });
                    button.dispatchEvent(event);
                });
                
                if (button.click) {
                    button.click();
                }
                
                return true;
            """, confirm_button)
            
            if success:
                logger.info("✓ 已点击确认按钮（JS强制点击）")
                time.sleep(0.3)
                return True
            else:
                return False
            
        except Exception as e:
            logger.warning(f"快速提交失败: {e}")
            return False
    
    def _save_screenshot(self, prefix):
        """保存截图"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]
            filename = f"{prefix}_{timestamp}.png"
            self.driver.save_screenshot(filename)
            logger.info(f"截图已保存: {filename}")
        except Exception as e:
            logger.warning(f"保存截图失败: {e}")
    
# ============ 在 LibrarySeatBooker 类中添加以下方法 ============

    def _check_current_page_state(self):
        """检测当前页面状态
        
        Returns:
            'booking': 在预约页面
            'logged_in': 已登录但不在预约页面
            'login': 在登录页面
            'unknown': 未知状态
        """
        try:
            current_url = self.driver.current_url.lower()
            
            # 检查是否在登录页
            if "login" in current_url:
                logger.info("📍 当前在登录页面")
                return 'login'
            
            # 检查是否在预约页面
            if "seatscreening" in current_url:
                # 进一步检查页面是否完全加载（有"明天"按钮）
                try:
                    tomorrow_btn = self.driver.find_element(
                        By.XPATH, "//div[contains(text(), '明天')]"
                    )
                    if tomorrow_btn:
                        logger.info("📍 当前在预约页面（已确认）")
                        return 'booking'
                except:
                    logger.info("📍 当前URL显示预约页面，但未完全加载")
                    return 'logged_in'
            
            # 已登录但不在预约页面
            logger.info("📍 当前已登录但不在预约页面")
            return 'logged_in'
            
        except Exception as e:
            logger.warning(f"检测页面状态失败: {e}")
            return 'unknown'


    def _ensure_on_booking_page(self):
        """确保当前在预约页面，如果不在则自动导航
        
        Returns:
            True: 成功到达预约页面
            False: 失败
        """
        try:
            logger.info("🔍 检查当前页面状态...")
            
            # 检测当前状态
            state = self._check_current_page_state()
            
            if state == 'booking':
                logger.info("✓ 已在预约页面，无需导航")
                return True
            
            elif state == 'logged_in':
                logger.info("⚠️ 不在预约页面，正在导航...")
                return self._navigate_to_booking_page()
            
            elif state == 'login':
                logger.error("❌ 已退出登录，需要重新登录")
                if self.login():
                    logger.info("✓ 重新登录成功，导航到预约页面...")
                    return self._navigate_to_booking_page()
                return False
            
            else:
                logger.warning("⚠️ 未知状态，尝试强制导航到预约页面...")
                return self._navigate_to_booking_page()
                
        except Exception as e:
            logger.error(f"确保预约页面失败: {e}")
            return False


    def _try_backup_seat_with_overlay_fix(self, backup_seat):
        """尝试备用座位 - 修复遮罩层问题版本
        
        这个方法会：
        1. 先检查并确保在正确的页面
        2. 处理可能存在的遮罩层
        3. 选择备用座位
        4. 提交预约
        
        Args:
            backup_seat: 备用座位号
            
        Returns:
            True: 成功
            False: 失败
        """
        try:
            logger.info(f"🔄 开始尝试备用座位 {backup_seat}...")
            
            # ===== 关键步骤1：确保在预约页面 =====
            if not self._ensure_on_booking_page():
                logger.error("❌ 无法到达预约页面")
                return False
            
            # 等待一下页面稳定
            time.sleep(0.5)
            
            # ===== 关键步骤2：处理可能的遮罩层 =====
            # 有时候弹窗关闭后会有遮罩层残留
            try:
                overlay = self.driver.find_element(By.XPATH, "//div[contains(@class, 'overlay')]")
                if overlay.is_displayed():
                    logger.info("检测到遮罩层，尝试点击移除...")
                    overlay.click()
                    time.sleep(0.3)
            except:
                pass  # 没有遮罩层，继续
            
            # ===== 关键步骤3：选择备用座位 =====
            logger.info(f"选择备用座位 {backup_seat}...")
            
            seat_element = None
            try:
                # 等待座位元素出现
                seat_element = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable((
                        By.XPATH,
                        f"//div[contains(@class, 'btn') and normalize-space(text())='{backup_seat}']"
                    ))
                )
            except:
                # 如果找不到，尝试模糊匹配
                try:
                    seat_element = WebDriverWait(self.driver, 2).until(
                        EC.element_to_be_clickable((
                            By.XPATH,
                            f"//div[contains(text(), '{backup_seat}') and contains(@class, 'btn')]"
                        ))
                    )
                except:
                    logger.error(f"❌ 找不到备用座位 {backup_seat}")
                    self._save_screenshot("backup_seat_not_found")
                    return False
            
            if seat_element:
                # 尝试JavaScript点击（避免遮挡问题）
                try:
                    self.driver.execute_script("arguments[0].click();", seat_element)
                    logger.info(f"✓ 已选择备用座位 {backup_seat}（JavaScript点击）")
                except:
                    # 普通点击作为后备
                    seat_element.click()
                    logger.info(f"✓ 已选择备用座位 {backup_seat}")
                
                time.sleep(0.5)
            
            # ===== 关键步骤4：点击立即预约 =====
            logger.info("点击立即预约按钮...")
            
            confirm_button = None
            try:
                confirm_button = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable((
                        By.XPATH,
                        "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]"
                    ))
                )
            except:
                try:
                    confirm_button = WebDriverWait(self.driver, 2).until(
                        EC.element_to_be_clickable((
                            By.XPATH,
                            "//button[contains(text(), '确认') or contains(text(), '立即预约')]"
                        ))
                    )
                except:
                    logger.error("❌ 找不到立即预约按钮")
                    self._save_screenshot("backup_confirm_not_found")
                    return False
            
            if confirm_button:
                # JavaScript点击
                try:
                    self.driver.execute_script("arguments[0].click();", confirm_button)
                    logger.info("✓ 已点击立即预约按钮（JavaScript）")
                except:
                    confirm_button.click()
                    logger.info("✓ 已点击立即预约按钮")
                
                time.sleep(1)
            
            # ===== 关键步骤5：检查结果 =====
            logger.info("检查预约结果...")
            
            # 检查是否成功
            try:
                success_element = WebDriverWait(self.driver, 3).until(
                    EC.presence_of_element_located((
                        By.XPATH,
                        "//*[contains(text(), '成功')]"
                    ))
                )
                if success_element:
                    logger.info(f"🎉 备用座位 {backup_seat} 预约成功！")
                    return True
            except:
                pass
            
            # 检查是否有弹窗（失败提示）
            if self._check_and_handle_popup(timeout=1):
                logger.warning(f"⚠️ 备用座位 {backup_seat} 预约失败（有弹窗）")
                return False
            
            # 无法确定结果
            logger.warning(f"⚠️ 备用座位 {backup_seat} 预约结果不明确")
            self._save_screenshot("backup_uncertain")
            return False
            
        except Exception as e:
            logger.error(f"备用座位预约失败: {e}")
            self._save_screenshot("backup_error")
            return False


    # ============ 修改 run() 方法中的重试逻辑 ============

    def run(self, seat_number=None, backup_seat=None):
        """执行完整的预约流程（立即执行）- 优化页面恢复版"""
        if seat_number is None:
            seat_number = Config.DEFAULT_SEAT
        if backup_seat is None:
            backup_seat = Config.BACKUP_SEAT
        
        browser_initialized = False
        logged_in = False
        
        try:
            logger.info(f"\n{'='*60}")
            logger.info("开始执行任务（智能页面恢复版）")
            logger.info(f"{'='*60}")
            
            # 1. 初始化浏览器
            if not self.init_driver(headless=False):
                raise Exception("浏览器初始化失败")
            browser_initialized = True
            
            # 2. 登录
            if not self.login():
                logger.error("登录失败，任务终止")
                return False
            logged_in = True
            logger.info("✓ 登录成功")
            
            # 3. 多次尝试预约
            for attempt in range(Config.MAX_RETRIES):
                if attempt > 0:
                    logger.info(f"\n{'='*50}")
                    logger.info(f"第 {attempt + 1}/{Config.MAX_RETRIES} 次尝试预约")
                    logger.info(f"{'='*50}")
                
                # ===== 关键改进：每次重试前检查页面状态 =====
                if not self._ensure_on_booking_page():
                    logger.warning("⚠️ 无法到达预约页面，等待后重试...")
                    time.sleep(2)
                    continue
                
                # 尝试主座位
                try:
                    logger.info(f"尝试预约主座位 {seat_number}...")
                    
                    seat_element = self._wait_for_clickable(
                        By.XPATH,
                        f"//div[contains(@class, 'btn') and normalize-space(text())='{seat_number}']",
                        timeout=5,
                        element_name=f"{seat_number}号座位"
                    )
                    
                    if not seat_element:
                        logger.warning(f"未找到 {seat_number} 号座位")
                        # 尝试备用座位
                        if self._try_backup_seat_with_overlay_fix(backup_seat):
                            return True
                        continue
                    
                    # JavaScript点击避免遮挡
                    self.driver.execute_script("arguments[0].click();", seat_element)
                    time.sleep(1)
                    logger.info(f"✓ 已选择 {seat_number} 号座位")
                    
                    # 查找确认按钮
                    confirm_button = self._wait_for_clickable(
                        By.XPATH,
                        "//*[@id='SeatScreening']/div[5]/div/div/div/div[2]/button[2]",
                        timeout=5,
                        element_name="立即预约按钮"
                    )
                    
                    if not confirm_button:
                        logger.warning("未找到立即预约按钮")
                        continue
                    
                    # JavaScript点击
                    self.driver.execute_script("arguments[0].click();", confirm_button)
                    time.sleep(2)
                    logger.info("✓ 已点击立即预约按钮")
                    
                    # 检查成功
                    success_element = self._wait_for_element(
                        By.XPATH,
                        "//*[contains(text(), '成功')]",
                        timeout=3,
                        element_name="成功提示"
                    )
                    
                    if success_element:
                        logger.info(f"🎉🎉🎉 成功预约 {seat_number} 号座位！🎉🎉🎉")
                        return True
                    else:
                        logger.warning("未看到成功提示")
                        
                        # 处理弹窗
                        if self._check_and_handle_popup(timeout=1):
                            logger.info("已处理弹窗，尝试备用座位...")
                        
                        # 尝试备用座位（带页面恢复）
                        if self._try_backup_seat_with_overlay_fix(backup_seat):
                            return True
                            
                except Exception as e:
                    logger.warning(f"预约主座位时出错: {e}")
                    # 尝试备用座位
                    try:
                        if self._try_backup_seat_with_overlay_fix(backup_seat):
                            return True
                    except:
                        pass
                
                # 本轮失败，准备下一轮
                if attempt < Config.MAX_RETRIES - 1:
                    logger.warning(f"本轮预约失败，等待 2 秒后重试...")
                    time.sleep(2)
            
            logger.error("❌ 多次尝试后仍无法完成预约")
            return False
                    
        except Exception as e:
            logger.error(f"运行出错: {e}")
            return False
        
        finally:
            if browser_initialized and self.driver:
                try:
                    logger.info("等待3秒后关闭浏览器...")
                    time.sleep(3)
                    self.driver.quit()
                    logger.info("浏览器已关闭")
                except:
                    pass
 
    def run_with_preparation(self, seat_number=None, backup_seat=None):
        """提前准备并精确提交的执行流程 - 极速响应版（改进版）
        
        特点：
        1. 提前登录选座，保持登录状态
        2. 7:00:00精确提交主座位
        3. 如果"未到时间"，自动重试主座位
        4. 如果"座位被占"，立即（<1秒）尝试备用座位
        5. 选座失败时快速重试，2秒等待（而非10秒）
        """
        if seat_number is None:
            seat_number = Config.DEFAULT_SEAT
        if backup_seat is None:
            backup_seat = Config.BACKUP_SEAT
        
        browser_initialized = False
        
        try:
            logger.info(f"\n{'='*60}")
            logger.info("开始执行任务（提前准备模式 - 智能弹窗处理版）")
            logger.info(f"主座位: {seat_number}, 备用座位: {backup_seat}")
            logger.info(f"{'='*60}")
            
            # 1. 初始化浏览器（只做一次）
            if not self.init_driver(headless=False):
                raise Exception("浏览器初始化失败")
            browser_initialized = True
            
            # 2. 登录（只做一次）
            if not self.login():
                logger.error("❌ 登录失败，任务终止")
                return False
            logger.info("✓ 登录成功，浏览器将保持打开")
            
            # 3. 选择主座位（允许快速重试，2秒等待而非10秒）
            seat_selected = False
            for attempt in range(Config.MAX_RETRIES):
                if attempt > 0:
                    logger.info(f"\n--- 第 {attempt + 1}/{Config.MAX_RETRIES} 次尝试选座 ---")
                    # 快速刷新重试（只等2秒）
                    try:
                        self.driver.refresh()
                        time.sleep(2)
                    except:
                        pass
                
                if self.select_seat(seat_number=seat_number, backup_seat=backup_seat):
                    seat_selected = True
                    break
                else:
                    logger.warning("⚠️ 选择座位失败")
                    if attempt < Config.MAX_RETRIES - 1:
                        logger.info("⚡ 快速重试（2秒后）...")
                        time.sleep(2)  # 从10秒改为2秒！
            
            if not seat_selected:
                logger.error("❌ 多次尝试后仍无法选择座位")
                return False
            
            # 4. 精确提交（内置智能弹窗处理机制）
            # submit_booking会自动处理：
            # - 等待到7:00:00
            # - 立即提交主座位
            # - 检测弹窗类型（0.5秒内）
            # - 如果"未到时间"，自动重试主座位
            # - 如果"座位被占"，立即切换到备用座位（<2秒）
            if self.submit_booking(backup_seat=backup_seat):
                logger.info("🎉🎉🎉 任务完成！🎉🎉🎉")
                return True
            else:
                logger.error("❌ 预约失败")
                return False
                    
        except Exception as e:
            logger.error(f"运行出错: {e}")
            return False
        
        finally:
            # 只在最后关闭浏览器
            if browser_initialized and self.driver:
                try:
                    logger.info("等待3秒后关闭浏览器...")
                    time.sleep(3)
                    self.driver.quit()
                    logger.info("浏览器已关闭")
                except:
                    pass


# ============ 定时任务部分 ============

def job_immediate():
    """定时执行的任务（立即执行模式）"""
    logger.info("\n" + "="*60)
    logger.info("开始执行预约任务（立即执行模式）")
    logger.info("="*60)
    
    username, password = read_config('config.txt')
    if username is None or password is None:
        logger.error("配置读取失败，退出")
        return
    
    booker = LibrarySeatBooker(username, password)
    booker.run()


def job_with_preparation():
    """定时执行的任务（提前准备模式）"""
    logger.info("\n" + "="*60)
    logger.info("开始执行预约任务（提前准备模式）")
    logger.info("="*60)
    
    username, password = read_config('config.txt')
    if username is None or password is None:
        logger.error("配置读取失败，退出")
        return
    
    booker = LibrarySeatBooker(username, password)
    booker.run_with_preparation()


# ============ 主程序 ============

if __name__ == "__main__":
    # 读取配置
    USERNAME, PASSWORD = read_config('config.txt')
    if USERNAME is None or PASSWORD is None:
        logger.error("配置读取失败，程序退出")
        exit(1)
    
    print("\n" + "="*60)
    print("图书馆座位预约系统 - 智能弹窗处理版 v3.0")
    print("="*60)
    
    # 显示Selenium版本
    try:
        import selenium
        print(f"Selenium版本: {selenium.__version__}")
    except:
        pass
    
    print(f"默认座位: {Config.DEFAULT_SEAT}")
    print(f"备用座位: {Config.BACKUP_SEAT}")
    print(f"提交时间: {Config.SUBMIT_HOUR:02d}:{Config.SUBMIT_MINUTE:02d}:{Config.SUBMIT_SECOND:02d}")
    
    # 选择运行模式
    print("\n选择运行模式：")
    print("1. 立即执行一次（测试-立即提交）")
    print("2. 立即执行一次（测试-等待到下一个目标时间）")
    print("3. 定时任务（每天目标时间立即执行）")
    print("4. 定时任务（提前启动，精确提交）⭐推荐")
    print("5. 退出")
    
    mode = input("请输入选择(1-5): ").strip()
    
    if mode == "1":
        # 立即执行测试
        logger.info("立即执行测试模式")
        booker = LibrarySeatBooker(USERNAME, PASSWORD)
        booker.run()
        
    elif mode == "2":
        # 等待到目标时间测试
        logger.info("等待目标时间测试模式")
        booker = LibrarySeatBooker(USERNAME, PASSWORD)
        booker.run_with_preparation()
        
    elif mode == "3":
        # 定时任务（立即执行）
        schedule_time = f"{Config.SUBMIT_HOUR:02d}:{Config.SUBMIT_MINUTE:02d}"
        schedule.every().day.at(schedule_time).do(job_immediate)
        
        logger.info(f"✓ 定时任务已设置，每天 {schedule_time} 立即执行")
        logger.info("程序将持续运行，按Ctrl+C退出...")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)
        except KeyboardInterrupt:
            logger.info("\n程序已停止")
            
    elif mode == "4":
        # 定时任务（提前准备）
        prepare_time = (
            datetime.now().replace(
                hour=Config.SUBMIT_HOUR, 
                minute=Config.SUBMIT_MINUTE
            ) - timedelta(minutes=Config.PREPARE_ADVANCE_MINUTES)
        ).strftime("%H:%M")
        
        schedule.every().day.at(prepare_time).do(job_with_preparation)
        
        logger.info(f"✓ 定时任务已设置")
        logger.info(f"每天 {prepare_time} 开始准备")
        logger.info(f"在 {Config.SUBMIT_HOUR:02d}:{Config.SUBMIT_MINUTE:02d}:{Config.SUBMIT_SECOND:02d} 精确提交")
        logger.info("程序将持续运行，按Ctrl+C退出...")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(30)
        except KeyboardInterrupt:
            logger.info("\n程序已停止")
    
    elif mode == "5":
        logger.info("退出程序")
        exit(0)
    
    else:
        logger.error("无效的选择")
        exit(1)


# ============ 使用说明 ============
"""
v3.0 改进要点：

✅ 智能弹窗处理（核心改进）
   - 区分"未到预约时间"和"座位被占"两种弹窗
   - 时间提前 → 自动重试主座位（最多5次，每次间隔1秒）
   - 时间推后/座位被占 → 立即切换备用座位（<1秒响应）

✅ 代码重构优化
   - 提取 _find_confirm_button() 方法
   - 提取 _try_backup_seat() 方法
   - 逻辑更清晰，易于维护

✅ 配置项增加
   - TIME_NOT_READY_RETRIES: "未到时间"的重试次数（默认5次）
   - TIME_NOT_READY_WAIT: "未到时间"重试间隔（默认1秒）

✅ 处理流程
   1. 7:00:00精确提交主座位
   2. 检测弹窗类型：
      - "未到时间" → 等待1秒后重试主座位（最多5次）
      - "座位被占" → 立即尝试备用座位
      - 无弹窗 → 检查是否成功
   3. 确保最快速度抢到座位

使用方法：
1. 确保config.txt存在且格式正确
2. 运行程序，选择模式4（推荐）
3. 程序会自动处理时间不一致的情况

依赖安装：
pip install selenium schedule

可选（自动管理驱动）：
pip install webdriver-manager
"""