import telebot
import asyncio
import os
import tempfile
from pyppeteer import launch
import time

# ================= 配置区 =================
API_TOKEN = '8769965647:AAEZyDbkE4Tbup0sVxzX4s8CpfQM0N6-r2A'
MY_ID =  5449439669
TARGET_URL = "https://spaceautogroup.base44.app/Home"
USER_EMAIL = "spaceautoevans@gmail.com"
USER_PWD = "c199667500"
# ==========================================

bot = telebot.TeleBot(API_TOKEN)

async def async_checkin():
    browser = None
    try:
        tmp_dir = tempfile.gettempdir() 
        img_path = os.path.join(tmp_dir, "tg_debug.png")
        result_path = os.path.join(tmp_dir, "tg_result.png")

        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.join(os.environ.get('LOCALAPPDATA', ''), r"Google\Chrome\Application\chrome.exe")
        ]
        exe_path = next((p for p in chrome_paths if os.path.exists(p)), None)
        
        # 启动浏览器：强制 1920x1080 分辨率，禁用信号处理
        browser = await launch(
            executablePath=exe_path,
            headless=True,
            handleSIGINT=False, handleSIGTERM=False, handleSIGHUP=False,
            args=[
                '--no-sandbox', 
                '--disable-setuid-sandbox', 
                '--disable-infobars',
                '--window-size=1920,1080'
            ]
        )
        page = await browser.newPage()
        await page.setViewport({'width': 1920, 'height': 1080})
        await page.evaluateOnNewDocument('() => { Object.defineProperty(navigator, "webdriver", { get: () => false }); }')
        # 1. 登录
        bot.send_message(MY_ID, "🌐 正在访问并登录...")
        await page.goto(TARGET_URL, {'waitUntil': 'networkidle2', 'timeout': 60000})
        
        if "login" in page.url:
            await page.type('input[type="email"]', USER_EMAIL)
            await page.type('input[type="password"]', USER_PWD)
            await page.keyboard.press('Enter')
            await asyncio.sleep(8)

        # 2. 点击左侧父菜单 Attendance (确保子菜单显示)
        bot.send_message(MY_ID, "📂 正在展开 Attendance 菜单...")
        await page.evaluate('''() => {
            const el = Array.from(document.querySelectorAll('*')).find(e => e.innerText && e.innerText.trim() === 'Attendance');
            if (el) el.click();
        }''')
        await asyncio.sleep(2)

        # 3. 点击子菜单 Clock In
        bot.send_message(MY_ID, "🖱️ 正在进入 Clock In 页面...")
        await page.evaluate('''() => {
            const el = Array.from(document.querySelectorAll('*')).find(e => e.innerText && e.innerText.trim() === 'Clock In');
            if (el) el.click();
        }''')
        await asyncio.sleep(5) # 等待打卡页加载

        # 4. 精准锁定指纹按钮 (w-40 h-40)
        bot.send_message(MY_ID, "🎯 正在锁定指纹按钮...")
        rect = await page.evaluate('''() => {
            const btn = document.querySelector('button.w-40.h-40');
            if (btn) {
                btn.scrollIntoView({block: "center"});
                const r = btn.getBoundingClientRect();
                return {x: r.left + r.width / 2, y: r.top + r.height / 2};
            }
            return null;
        }''')

        if not rect:
            # 兜底：如果点不到菜单，直接跳转 URL
            bot.send_message(MY_ID, "⚠️ 菜单点击失败，尝试直接跳转 URL...")
            await page.goto("https://spaceautogroup.base44.app/Attendance/ClockIn", {'waitUntil': 'networkidle2'})
            await asyncio.sleep(5)
            # 再次尝试获取坐标
            rect = await page.evaluate('''() => {
                const btn = document.querySelector('button.w-40.h-40');
                if (btn) {
                    const r = btn.getBoundingClientRect();
                    return {x: r.left + r.width / 2, y: r.top + r.height / 2};
                }
                return null;
            }''')

        if rect:
            # 执行物理点击
            await page.mouse.click(rect['x'], rect['y'])
            # 补刀
            await page.evaluate('() => { const b = document.querySelector("button.w-40.h-40"); if(b) b.click(); }')
            
            bot.send_message(MY_ID, "⏳ 点击已发送，等待响应...")
            await asyncio.sleep(12)

            # 5. 处理迟到反思
            # is_late = await page.evaluate('''() => document.body.innerText.includes('YOU ARE LATE')''')
            # if is_late:
            #     bot.send_message(MY_ID, "📝 发现迟到弹窗，正在自动写小作文...")
            #     reflection = "I apologize for being late. I will manage my time better to ensure punctuality in the future. Thank you for your understanding."
            #     await page.type('textarea', reflection)
            #     await asyncio.sleep(1)
            #     await page.evaluate('''() => {
            #         const btns = Array.from(document.querySelectorAll('button'));
            #         const sub = btns.find(b => b.innerText.includes('Submit'));
            #         if (sub) sub.click();
            #     }''')
            #     await asyncio.sleep(5)

            await page.screenshot({'path': result_path})
            with open(result_path, "rb") as f:
                bot.send_photo(MY_ID, f, caption="✅ 流程执行完毕。")
            return "🚀 任务结束。"
        else:
            return "❌ 无法找到打卡指纹按钮。"

    except Exception as e:
        current_time = time.strftime('%Y-%m-%d %H:%M:%S')
        error_info = f"[{current_time}] {str(e)}\n"
        
        # 尝试写入日志，如果失败（比如你正打开着文件），仅在控制台提示，不让程序崩溃
        try:
            with open("error_log.txt", "a", encoding="utf-8") as f:
                f.write(error_info)
        except Exception as log_e:
            print(f"⚠️ 无法写入日志文件 (可能是文件被占用): {log_e}")
            
        return f"🔥 运行出错: {str(e)}"
    finally:
        if browser:
            await browser.close()

def perform_checkin():
    try:
        new_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(new_loop)
        res = new_loop.run_until_complete(async_checkin())
        new_loop.close()
        return res
    except Exception as e:
        return f"❌ 引擎错误: {str(e)}"

@bot.message_handler(commands=['checkin'])
def handle_checkin(message):
    if message.from_user.id == MY_ID:
        bot.send_message(MY_ID, "🤖 收到指令，开始执行分步点击流程...")
        result = perform_checkin()
        bot.send_message(MY_ID, result)

@bot.message_handler(commands=['ping'])
def handle_ping(message):
    if message.from_user.id == MY_ID:
        bot.reply_to(message, f"🫡 机器人在线！当前时间: {time.strftime('%H:%M:%S')}")

if __name__ == "__main__":
    # --- 长期运行重连补丁 ---
    while True:
        try:
            print(f"🤖 机器人运行中... ({time.strftime('%H:%M:%S')})")
            bot.polling(none_stop=True, timeout=60, skip_pending=True)
        except Exception as e:
            print(f"📡 网络异常，5秒后重连: {e}")
            time.sleep(5)