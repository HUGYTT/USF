import requests
import time
import json
import os
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =========================
# تنظیمات اصلی (قابل تغییر)
# =========================
TOKEN = '8943676745:AAEk9F-pETgsigISe8dp2ZbQRqoNPaUIn3s'
BASE_URL = f'https://api.telegram.org/bot{TOKEN}/'
DB_FILE = "budget_db.json"
REPORT_GROUP_ID = 5190265355
EXPORT_PROFIT_CAP = 500000

# آیدی‌های کلیدی
BANK_CHIEF_ID = 995232559
BANK_CHIEF_NAME = "رییس بانک سیب"
SUPER_ADMINS = [1905999203] # فقط رییس بانک سیب به عنوان ادمین در این لیست است.
MY_PERSONAL_ID = 1905999203

# =========================
# دسترسی خرید
# =========================
BUY_ACCESS = {
    "وزیر جنگ": [1905999203, 1846120273],
    "وزیر دفاع": [1905999203, 2053713724],
    "تیم تجسس": [1905999203],
    "فرمانده سپاه پاسداران": [1905999203, 1030561482],
    "فرمانده ارتش و نیروی هوایی": [1905999203, 714639637],
    "فرمانده نیروی آبی": [1905999203, 127555496]
}

# =========================
# توابع دیتابیس
# =========================
def get_default_organs():
    return {
        BANK_CHIEF_NAME: {"budget": 500000000, "export_profit": 0, "inventory": {}, "items": {}},
        "وزیر جنگ": {"budget": 0, "export_profit": 0, "inventory": {}, "items": {"جنگنده": 300000, "تانک": 100000, "نفربر": 80000, "موشک":25000, "پهباد": 20000,"لانچر":80000}},
        "وزیر دفاع": {"budget": 0, "export_profit": 0, "inventory": {}, "items": {"پدافند": 450000, "اسلحه": 15000, "جنگنده": 300000, "پهپاد": 75000, "موشک": 25000}},
        "تیم تجسس": {"budget": 0, "export_profit": 0, "inventory": {}, "items": {"پهپاد": 75000, "دوربین": 5000, "شنود": 5000}},
        "فرمانده سپاه پاسداران": {"budget": 0, "export_profit": 0, "inventory": {}, "items": {"موشک": 25000, "قایق تندرو": 120000}},
        "فرمانده ارتش و نیروی هوایی": {"budget": 0, "export_profit": 0, "inventory": {}, "items": {"دیلدو مذهبی پسند خاردار": 500000}},
        "فرمانده نیروی آبی": {"budget": 0, "export_profit": 0, "inventory": {}, "items": {"ناوچه": 100000, "زیردریایی": 300000, "ناو": 350000, "ناوشکن": 250000, "قایف تندرو": 120000}}
    }

def load_db():
    defaults = get_default_organs()

    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            for org_name, org_info in defaults.items():
                if org_name not in data['organs']:
                    data['organs'][org_name] = org_info
                else:
                    data['organs'][org_name]['items'] = org_info['items']

            save_db(data)
            return data

        except Exception as e:
            print(f"Error loading DB: {e}")

    print("Creating new database file with default organs.")

    data = {
        "organs": get_default_organs(),
        "requests": []
    }

    save_db(data)
    return data

def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

# =========================
# توابع پیام‌رسان
# =========================
def send_msg(chat_id, text, reply_markup=None):
    payload = {'chat_id': chat_id, 'text': text}
    if reply_markup:
        payload['reply_markup'] = reply_markup
    try:
        response = requests.post(BASE_URL + 'sendMessage', json=payload, verify=False)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error sending message: {e}")
        return None

def edit_msg(chat_id, msg_id, text, reply_markup=None):
    payload = {'chat_id': chat_id, 'message_id': msg_id, 'text': text}
    if reply_markup:
        payload['reply_markup'] = reply_markup
    try:
        response = requests.post(BASE_URL + 'editMessageText', json=payload, verify=False)
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error editing message: {e}")
        return None

def answer_callback(cb_id, text=None):
    requests.post(BASE_URL + 'answerCallbackQuery', json={'callback_query_id': cb_id, 'text': text or ""}, verify=False)

def get_main_menu():
    return {'inline_keyboard': [
        [{'text': '🛒 خرید', 'callback_data': 'act_buy'}, {'text': '💰 فروش (80%)', 'callback_data': 'act_sell'}],
        [{'text': '🌍 صادرات (100%)', 'callback_data': 'act_export'}, {'text': '🏭 تولید ملی', 'callback_data': 'act_produce'}],
        [{'text': '🚫 مفقودی', 'callback_data': 'act_lost'}, {'text': '📊 وضعیت', 'callback_data': 'm_status'}],
        [{'text': '📢 اعلام وضعیت', 'callback_data': 'm_alert'}, {'text': '➕ افزایش بودجه ارگان', 'callback_data': 'm_inc'}],
        [{'text': '📝 درخواست افزایش بودجه (رسمی)', 'callback_data': 'm_req_budget'}]
    ]}

# =========================
# بدنه اصلی ربات
# =========================
user_states = {}

def main():
    last_update_id = 0
    print("🚀 ربات با مدیریت رییس بانک سیب فعال شد...")
    
    while True:
        try:
            url = BASE_URL + f'getUpdates?offset={last_update_id + 1}'
            response = requests.get(url, verify=False)
            response.raise_for_status()
            updates = response.json()
            
            if updates.get('ok') and updates.get('result'):
                for update in updates['result']:
                    last_update_id = update['update_id']
                    
                    if 'message' in update:
                        msg = update['message']
                        chat_id = msg['chat']['id']
                        text = msg.get('text', '')
                        user_id = msg.get('from', {}).get('id')
                        user_name = msg.get('from', {}).get('first_name', 'نامشخص')
                        print(f"🆔 ID: {chat_id} | Name: {msg['chat'].get('title', 'Private/User')} | Text: {text}")

                        if user_id != MY_PERSONAL_ID:
                            send_msg(MY_PERSONAL_ID, f"📩 پیام از: {user_name} ({user_id}):\n{text}")

                        if text.startswith("ارسال:") and user_id in SUPER_ADMINS:
                            announcement = text.replace("ارسال:", "").strip()
                            if announcement:
                                send_msg(REPORT_GROUP_ID, announcement)
                            continue

                        if text == "آیدی":
                            send_msg(chat_id, f"آیدی این چت: `{chat_id}`")
                            continue

                        if text == "/start" or text == "منو":
                            user_states.pop(chat_id, None)
                            send_msg(chat_id, "🏮 خوش آمدید.\nگزینه مورد نظر را انتخاب کنید:", get_main_menu())
                            continue

                        if chat_id in user_states:
                            state = user_states[chat_id]
                            db = load_db()
                            organs = db["organs"]
                            
                            if state['step'] == 'get_count':
                                try:
                                    count_text = ''.join(filter(str.isdigit, text))
                                    if not count_text:
                                        raise ValueError("Input contains no digits.")
                                    count = int(count_text)
                                    if count <= 0:
                                        raise ValueError("Count must be positive.")

                                    organ = state['organ']
                                    item = state['item']
                                    action = state['action']
                                    
                                    if action == 'buy':
                                        if item not in organs[organ]['items']:
                                            send_msg(chat_id, f"❌ آیتم '{item}' در ارگان '{organ}' یافت نشد.")
                                            user_states.pop(chat_id, None)
                                            continue
                                        price = organs[organ]['items'][item] * count
                                        
                                        if organs[BANK_CHIEF_NAME]['budget'] >= price:
                                            user_states[chat_id].update({'step': 'get_desc', 'count': count, 'price': price})
                                            send_msg(chat_id, f"📝 هزینه: {price} سیب (از بانک مرکزی).\nلطفاً توضیحات را وارد کنید:")
                                        else:
                                            send_msg(chat_id, "❌ بودجه رییس بانک مرکزی کافی نیست.")
                                            user_states.pop(chat_id, None)
                                    
                                    elif action in ['sell', 'produce', 'export', 'lost']:
                                        user_states[chat_id].update({'step': 'get_desc', 'count': count})
                                        send_msg(chat_id, "📝 توضیحات عملیات را وارد کنید:")
                                except ValueError as ve:
                                    send_msg(chat_id, f"⚠️ ورودی نامعتبر: {ve}. لطفاً عدد صحیح مثبت وارد کنید.")
                                except Exception as e:
                                    send_msg(chat_id, f"خطای غیرمنتظره در ورود تعداد: {e}")
                                    user_states.pop(chat_id, None)

                            elif state['step'] == 'get_desc':
                                organ = state.get('organ')
                                item = state.get('item')
                                count = state.get('count', 0)
                                action = state.get('action')
                                price = state.get('price', 0)
                                description = text
                                
                                db = load_db()
                                organs = db["organs"]
                                
                                report_message = ""
                                success_message = "✅ عملیات با موفقیت ثبت شد."

                                if action == 'buy':
                                    if organs[organ]['budget'] >= price:
                                        organs[organ]['budget'] -= price
                                        organs[organ]['inventory'][item] = organs[organ].get('inventory', {}).get(item, 0) + count
                                        report_message = f"🛒 **خرید**\n🏛 ارگان: {organ}\n📦 کالا: {item}\n🔢 تعداد: {count}\n💰 هزینه: {price}\n📝 توضیح: {description}"
                                    else:
                                        success_message = "❌ بودجه کافی نیست. عملیات لغو شد."
                                
                                elif action == 'sell':
                                    current_stock = organs[organ]['inventory'].get(item, 0)
                                    if current_stock >= count:
                                        price_per_item = organs[organ]['items'][item]
                                        total_sale_price = price_per_item * count * 0.8
                                        
                                        organs[organ]['inventory'][item] = current_stock - count
                                        organs[organ]['budget'] += total_sale_price
                                        organs[organ]['export_profit'] = organs[organ].get('export_profit', 0) + total_sale_price
                                        
                                        report_message = f"💰 **فروش (80%)**\n🏛 ارگان: {organ}\n📦 کالا: {item}\n🔢 تعداد: {count}\n💰 مبلغ دریافتی: {total_sale_price:.2f}\n📝 توضیح: {description}"
                                    else:
                                        success_message = f"❌ موجودی {item} در ارگان {organ} کافی نیست. موجودی فعلی: {current_stock}"
                                
                                elif action == 'export':
                                    current_stock = organs[organ]['inventory'].get(item, 0)
                                    if current_stock >= count:
                                        price_per_item = organs[organ]['items'][item]
                                        total_export_price = price_per_item * count * 1
                                        
                                        if organs[organ]['export_profit'] + total_export_price > EXPORT_PROFIT_CAP:
                                            excess = (organs[organ]['export_profit'] + total_export_price) - EXPORT_PROFIT_CAP
                                            success_message = f"❌ سقف سود صادرات ({EXPORT_PROFIT_CAP:,} سیب) تکمیل شده است. سود مازاد: {excess:.2f} سیب.\nلطفاً با رییس بانک سیب هماهنگ کنید."
                                        else:
                                            organs[organ]['inventory'][item] = current_stock - count
                                            organs[organ]['export_profit'] += total_export_price
                                            
                                            report_message = f"🌍 **صادرات (120%)**\n🏛 ارگان: {organ}\n📦 کالا: {item}\n🔢 تعداد: {count}\n💰 سود حاصل از صادرات: {total_export_price:.2f}\n📝 توضیح: {description}"
                                    else:
                                        success_message = f"❌ موجودی {item} در ارگان {organ} کافی نیست. موجودی فعلی: {current_stock}"

                                elif action == 'produce':
                                    if item not in organs[organ]['items']:
                                        success_message = f"❌ آیتم '{item}' برای ارگان '{organ}' تعریف نشده است."
                                    else:
                                        price_per_item = organs[organ]['items'][item]
                                        produced_export_value = price_per_item * count * 1

                                        if organs[organ].get('export_profit', 0) + produced_export_value > EXPORT_PROFIT_CAP:
                                            excess = (organs[organ].get('export_profit', 0) + produced_export_value) - EXPORT_PROFIT_CAP
                                            success_message = (
                                                f"❌ سقف سود صادرات ({EXPORT_PROFIT_CAP:,} سیب) تکمیل شده است.\n"
                                                f"سود/مبلغ مازاد: {excess:,.2f} سیب.\n"
                                                f"لطفاً با رییس بانک سیب هماهنگ کنید."
                                            )
                                        else:
                                            organs[organ]['export_profit'] = organs[organ].get('export_profit', 0) + produced_export_value
                                            report_message = (
                                                f"🏭 **تولید ملی (صادرات مستقیم 100%)**\n"
                                                f"🏛 ارگان: {organ}\n"
                                                f"📦 کالا: {item}\n"
                                                f"🔢 تعداد تولید/صادرات: {count:,}\n"
                                                f"💰 مبلغ/سود صادراتی: {produced_export_value:,.2f}\n"
                                                f"📝 توضیح: {description}"
                                            )
                                            success_message = "✅ تولید ثبت شد و به صورت مستقیم صادر شد."
                                
                                elif action == 'lost':
                                    organs[organ]['inventory'][item] = organs[organ].get('inventory', {}).get(item, 0) - count
                                    if organs[organ]['inventory'][item] < 0:
                                        organs[organ]['inventory'][item] = 0
                                    
                                    report_message = f"🚫 **کالای مفقودی**\n🏛 ارگان: {organ}\n📦 کالا: {item}\n🔢 تعداد: {count}\n📝 توضیح: {description}"

                                if report_message:
                                    save_db(db)
                                    send_msg(REPORT_GROUP_ID, report_message)
                                    send_msg(chat_id, report_message)
                                
                                send_msg(chat_id, success_message)
                                user_states.pop(chat_id, None)

                            elif state['step'] == 'req_budget_val':
                                try:
                                    val_text = ''.join(filter(str.isdigit, text))
                                    if not val_text:
                                        raise ValueError("Input contains no digits.")
                                    val = int(val_text)
                                    if val <= 0:
                                        raise ValueError("Amount must be positive.")

                                    user_states[chat_id].update({'step': 'req_budget_reason', 'val': val})
                                    send_msg(chat_id, "📌 دلیل و توضیحات درخواست را وارد کنید:")
                                except ValueError as ve:
                                    send_msg(chat_id, f"⚠️ ورودی نامعتبر: {ve}. لطفاً عدد صحیح مثبت وارد کنید.")
                                except Exception as e:
                                    send_msg(chat_id, f"خطای غیرمنتظره در ورود مبلغ بودجه: {e}")
                                    user_states.pop(chat_id, None)

                            elif state['step'] == 'req_budget_reason':
                                val = state['val']
                                organ_requested = state.get('organ', 'نامشخص')
                                description = text
                                
                                if user_id == BANK_CHIEF_ID:
                                    receivers = SUPER_ADMINS
                                    target_label = f"{BANK_CHIEF_NAME} (خودش)"
                                    inline_keyboard_for_receiver = None
                                else:
                                    receivers = [BANK_CHIEF_ID]
                                    target_label = f"ارگان '{organ_requested}'"
                                    inline_keyboard_for_receiver = {
                                        'inline_keyboard': [[
                                            {'text': '✅ تایید', 'callback_data': f'approve_req_{user_id}_{organ_requested}_{val}'},
                                            {'text': '❌ رد', 'callback_data': f'reject_req_{user_id}_{organ_requested}_{val}'}
                                        ]]
                                    }
                                
                                req_msg = (
                                    f"📩 **درخواست جدید افزایش بودجه**\n"
                                    f"👤 فرستنده: {user_name} (ID: {user_id})\n"
                                    f"🏛 برای: {target_label}\n"
                                    f"💰 مبلغ: {val}\n"
                                    f"📝 علت: {description}"
                                )
                                
                                for r_id in receivers:
                                    send_msg(r_id, req_msg, reply_markup=inline_keyboard_for_receiver)

                                send_msg(chat_id, "✅ درخواست شما برای مراجع مربوطه ارسال شد.")
                                user_states.pop(chat_id, None)

                            elif state['step'] == 'inc_direct_val':
                                try:
                                    val_text = ''.join(filter(str.isdigit, text))
                                    if not val_text:
                                        raise ValueError("Input contains no digits.")
                                    val = int(val_text)
                                    if val <= 0:
                                        raise ValueError("Amount must be positive.")

                                    target_organ = state['target']
                                    db = load_db()
                                    organs = db["organs"]

                                    if organs[BANK_CHIEF_NAME]['budget'] >= val:
                                        organs[BANK_CHIEF_NAME]['budget'] -= val
                                        organs[target_organ]['budget'] += val
                                        save_db(db)
                                        
                                        success_msg = f"✅ مبلغ {val} از بودجه شما کسر و به {target_organ} واریز شد."
                                        report_msg = f"➕ **افزایش مستقیم بودجه**\n🏛 ارگان مقصد: {target_organ}\n💰 مبلغ: {val}\n🏦 توسط: {BANK_CHIEF_NAME}"
                                        
                                        send_msg(chat_id, success_msg)
                                        send_msg(REPORT_GROUP_ID, report_msg)
                                    else:
                                        send_msg(chat_id, "❌ بودجه شما کافی نیست.")
                                    user_states.pop(chat_id, None)
                                except ValueError as ve:
                                    send_msg(chat_id, f"⚠️ ورودی نامعتبر: {ve}. لطفاً عدد صحیح مثبت وارد کنید.")
                                except Exception as e:
                                    send_msg(chat_id, f"خطای غیرمنتظره در ورود مبلغ افزایش بودجه: {e}")
                                    user_states.pop(chat_id, None)

                    elif 'callback_query' in update:
                        cb = update['callback_query']
                        data = cb['data']
                        chat_id = cb['message']['chat']['id']
                        msg_id = cb['message']['message_id']
                        user_id = cb.get('from', {}).get('id')
                        
                        db = load_db()
                        organs = db["organs"]

                        if data == 'back_to_main':
                            user_states.pop(chat_id, None)
                            edit_msg(chat_id, msg_id, "🏮 منوی اصلی:", get_main_menu())

                        elif data == 'm_status':
                            db = load_db()
                            organs = db["organs"]
                            
                            status_message = "📊 **وضعیت کلی ارگان‌ها:**\n\n"
                            status_message += f"🏦 **{BANK_CHIEF_NAME} (خزانه):**\n"
                            status_message += f"   - بودجه: {organs[BANK_CHIEF_NAME]['budget']:,} سیب\n"
                            status_message += f"   - سود خالص صادرات: {organs[BANK_CHIEF_NAME].get('export_profit', 0):,.2f} سیب\n\n"

                            for organ_name, organ_data in organs.items():
                                if organ_name == BANK_CHIEF_NAME:
                                    continue

                                status_message += f"🏛 **{organ_name}:**\n"
                                status_message += f"   - بودجه: {organ_data['budget']:,} سیب\n"
                                
                                if organ_data.get('inventory'):
                                    status_message += "   - موجودی انبار:\n"
                                    for item, count in organ_data['inventory'].items():
                                        if count > 0:
                                            status_message += f"      • {item}: {count:,}\n"
                                else:
                                    status_message += "   - انبار خالی است.\n"
                                status_message += "\n"
                            
                            reply_markup = {'inline_keyboard': [[{'text': '🔙 بازگشت', 'callback_data': 'back_to_main'}]]}
                            edit_msg(chat_id, msg_id, status_message, reply_markup)
                            answer_callback(cb['id'])

                        elif data == 'm_req_budget':
                            allowed_organs = organs.keys() if user_id == BANK_CHIEF_ID else [o for o in organs.keys() if user_id in BUY_ACCESS.get(o, [])]
                            
                            if not allowed_organs:
                                answer_callback(cb['id'], "شما دسترسی به هیچ ارگانی برای درخواست بودجه ندارید.")
                                continue
                            
                            btns = [[{'text': o, 'callback_data': f"rbq_{o}"}] for o in allowed_organs]
                            btns.append([{'text': '🔙 بازگشت', 'callback_data': 'back_to_main'}])
                            edit_msg(chat_id, msg_id, "درخواست افزایش بودجه برای کدام ارگان؟", {'inline_keyboard': btns})

                        elif data.startswith("rbq_"):
                            organ_name = data.replace("rbq_", "", 1)
                            user_states[chat_id] = {'step': 'req_budget_val', 'organ': organ_name}
                            send_msg(chat_id, f"💰 مبلغ درخواستی برای '{organ_name}' را وارد کنید:")
                            answer_callback(cb['id'])

                        elif data == 'm_inc':
                            if user_id == BANK_CHIEF_ID:
                                btns = [[{'text': o, 'callback_data': f"dir_{o}"}] for o in organs.keys() if o != BANK_CHIEF_NAME]
                                btns.append([{'text': '🔙 بازگشت', 'callback_data': 'back_to_main'}])
                                edit_msg(chat_id, msg_id, "واریز مستقیم از خزانه به کدام ارگان؟", {'inline_keyboard': btns})
                            else:
                                answer_callback(cb['id'], "❌ فقط رییس بانک سیب دسترسی دارد.")

                        elif data.startswith("dir_"):
                            target_organ = data.replace("dir_", "", 1)
                            user_states[chat_id] = {'step': 'inc_direct_val', 'target': target_organ}
                            send_msg(chat_id, f"مبلغ واریزی به '{target_organ}' را وارد کنید:")
                            answer_callback(cb['id'])

                        elif data.startswith("act_"):
                            action = data.replace("act_", "", 1)
                            
                            if user_id == BANK_CHIEF_ID:
                                allowed_organs_list = [o for o in organs.keys() if o != BANK_CHIEF_NAME]
                            else:
                                allowed_organs_list = [o for o in organs.keys() if o != BANK_CHIEF_NAME and user_id in BUY_ACCESS.get(o, [])]
                            
                            if not allowed_organs_list:
                                answer_callback(cb['id'], "شما به هیچ ارگانی برای این عملیات دسترسی ندارید.")
                                continue

                            btns = [[{'text': o, 'callback_data': f"og_{action}_{o}"}] for o in allowed_organs_list]
                            btns.append([{'text': '🔙 بازگشت', 'callback_data': 'back_to_main'}])
                            edit_msg(chat_id, msg_id, f"انتخاب ارگان برای '{action}':", {'inline_keyboard': btns})
                            answer_callback(cb['id'])

                        elif data.startswith("og_"):
                            parts = data.split("_", 2)
                            action = parts[1]
                            organ_name = parts[2]
                            
                            if organ_name not in organs:
                                answer_callback(cb['id'], f"خطا: ارگان '{organ_name}' یافت نشد.")
                                continue

                            items_available = organs[organ_name]['items']
                            if not items_available:
                                answer_callback(cb['id'], f"هیچ آیتمی برای ارگان '{organ_name}' تعریف نشده است.")
                                continue

                            btns = [[{'text': item, 'callback_data': f"it_{action}_{organ_name}_{item}"}] for item in items_available.keys()]
                            btns.append([{'text': '🔙 بازگشت', 'callback_data': 'back_to_main'}])
                            edit_msg(chat_id, msg_id, f"آیتم را انتخاب کنید ({organ_name}):", {'inline_keyboard': btns})
                            answer_callback(cb['id'])

                        elif data.startswith("it_"):
                            parts = data.split("_", 3)
                            action, organ_name, item_name = parts[1], parts[2], parts[3]
                            
                            price = organs[organ_name]['items'][item_name]
                            current_budget = organs[organ_name]['budget']
                            
                            user_states[chat_id] = {'step': 'get_count', 'action': action, 'organ': organ_name, 'item': item_name}
                            
                            info_text = (
                                f"📦 کالا: {item_name}\n"
                                f"💰 قیمت هر واحد: {price:,} سیب\n"
                                f"🏦 بودجه فعلی ارگان: {current_budget:,} سیب\n\n"
                                f"🔢 تعداد مورد نظر را وارد کنید:"
                            )
                            send_msg(chat_id, info_text)
                            answer_callback(cb['id'])
                        elif data.startswith("approve_req_") or data.startswith("reject_req_"):
                            parts = data.split("_", 4) 
                            
                            if len(parts) < 5:
                                answer_callback(cb['id'], "خطا: ساختار داده دکمه نامعتبر است.")
                                continue

                            action_type = parts[0]
                            requester_id_str = parts[2]
                            requested_organ = parts[3]
                            requested_amount_str = parts[4]

                            try:
                                requester_id = int(requester_id_str)
                                requested_amount = int(requested_amount_str)
                            except ValueError:
                                answer_callback(cb['id'], "خطا در استخراج آیدی یا مبلغ.")
                                continue

                            db = load_db()
                            organs = db["organs"]
                            
                            response_text_for_user = "" 
                            response_text_for_requester = ""
                            report_message_to_group = "" 

                            if action_type == "approve":
                                if organs[BANK_CHIEF_NAME]['budget'] >= requested_amount:
                                    organs[BANK_CHIEF_NAME]['budget'] -= requested_amount
                                    if requested_organ in organs:
                                        organs[requested_organ]['budget'] += requested_amount
                                        response_text_for_user = f"✅ تایید و واریز شد به {requested_organ}"
                                        response_text_for_requester = f"✅ درخواست بودجه شما برای '{requested_organ}' به مبلغ {requested_amount:,} تایید و واریز شد."
                                        report_message_to_group = f"✅ **تایید بودجه**\n🏛 ارگان: {requested_organ}\n💰 مبلغ: {requested_amount:,}\n👤 توسط: {BANK_CHIEF_NAME}"
                                        save_db(db)
                                    else:
                                        response_text_for_user = "❌ ارگان یافت نشد."
                                else:
                                    response_text_for_user = "❌ موجودی خزانه کافی نیست."

                            elif action_type == "reject":
                                response_text_for_user = f"❌ درخواست {requested_organ} رد شد."
                                response_text_for_requester = f"❌ درخواست بودجه شما برای '{requested_organ}' رد شد."
                                report_message_to_group = f"❌ **رد درخواست بودجه**\n🏛 ارگان: {requested_organ}\n💰 مبلغ: {requested_amount:,}"
                            
                            answer_callback(cb['id'], response_text_for_user)
                            
                            try:
                                edit_msg(chat_id, msg_id, f"{cb['message']['text']}\n\n**نتیجه:** {response_text_for_user}")
                            except:
                                send_msg(chat_id, f"**نتیجه:** {response_text_for_user}")
                            
                            if response_text_for_requester:
                                send_msg(requester_id, response_text_for_requester)

                            if report_message_to_group:
                                send_msg(REPORT_GROUP_ID, report_message_to_group)

                        else:
                            answer_callback(cb['id'], "❌ دکمه نامعتبر.")

        except requests.exceptions.RequestException as e:
            print(f"HTTP Request Error: {e}")
            time.sleep(5)
        except Exception as e:
            print(f"General Error in main loop: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(2)
            
        time.sleep(1)

if __name__ == '__main__':
    main()