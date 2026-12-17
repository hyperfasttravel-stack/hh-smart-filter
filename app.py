import re
import ssl
import time
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from http.server import HTTPServer, SimpleHTTPRequestHandler

CACHE = {}
CACHE_TTL = 600
SSL_CTX = ssl._create_unverified_context()

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8',
    'Accept-Language': 'ru-RU,ru;q=0.9',
}

# Мусорные слова, которые отсекаем ещё на стороне Python,
# чтобы не гонять их в браузер. Это дополнение к стоп-словам в index.html.
SERVER_STOP = [
    'senior', 'lead', 'руководитель', 'директор', 'операционный',
    'от 3 лет', 'от 5 лет', 'холодные звонки', 'продажам', 'продавец',
    'smm', 'маркетолог', 'таргетолог', 'копирайтер', 'дизайнер',
    'бухгалтер', 'логист', 'вэд', 'амбассадор', 'маркетплейс',
    'wildberries', 'вайлдберриз', 'ozon', 'озон', 'курьер', 'водитель',
    'вахта', 'колл-центр', 'менеджер', 'продюсер', 'представитель',
    'супервайзер', 'диспетчер', 'секретарь', 'делопроизводитель',
    'сервис-инженер', 'сервисный инженер',
]


def fetch_rss(text, exp, schedule, area='113', search_field='name'):
    """
    Один запрос к RSS hh.ru.
    search_field='name' — искать только по названию вакансии (меньше мусора).
    Если search_field не сработает — попробуем без него.
    """
    params = {
        'text': text,
        'area': area,
        'per_page': '100',
        'order_by': 'publication_time',
        'search_field': search_field,
    }
    if exp and exp != 'any':
        params['experience'] = exp
    if schedule == 'remote':
        params['schedule'] = 'remote'

    url = 'https://hh.ru/search/vacancy/rss?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)

    try:
        with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as resp:
            xml_bytes = resp.read()
    except Exception as e:
        print(f"⚠️ RSS '{text}' (search_field={search_field}) не ответил: {e}")
        return []

    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        print(f"⚠️ XML parse error для '{text}': {e}")
        return []

    items = []
    for item in root.findall('.//item'):
        link = (item.findtext('link') or '').strip()
        title = (item.findtext('title') or '').strip()
        desc = (item.findtext('description') or '').strip()
        pub_date = (item.findtext('pubDate') or '').strip()

        clean_desc = re.sub(r'<[^>]+>', ' ', desc)
        clean_desc = re.sub(r'\s+', ' ', clean_desc).strip()

        emp_match = re.search(r'Вакансия компании:\s*(.+?)\s*(?:Создана:|Регион:|$)', clean_desc)
        employer_name = emp_match.group(1).strip() if emp_match else 'Компания на hh.ru'

        reg_match = re.search(r'Регион:\s*(.+?)\s*(?:Предполагаемый|Требования:|Обязанности:|$)', clean_desc)
        region_name = reg_match.group(1).strip() if reg_match else 'Россия'

        sal_obj = None
        sal_match = re.search(r'дохода:\s*(?:от|до)?\s*(\d[\d\s]{2,10})\s*(?:–|-|до)?\s*(\d[\d\s]{2,10})?\s*(руб|₽|RUR|USD|EUR)', clean_desc, re.I)
        if sal_match:
            v_from = int(re.sub(r'\s+', '', sal_match.group(1)))
            v_to = int(re.sub(r'\s+', '', sal_match.group(2))) if sal_match.group(2) else None
            cur_raw = sal_match.group(3).upper()
            cur = 'RUR' if cur_raw in ('РУБ', '₽', 'RUR') else cur_raw
            sal_obj = {'from': v_from, 'to': v_to, 'currency': cur}

        short_body = re.sub(r'^.*?Предполагаемый уровень месячного дохода:.*?(?:руб\.|₽|указан)\s*', '', clean_desc).strip()
        if not short_body:
            short_body = clean_desc

        items.append({
            'id': link,
            'name': title,
            'alternate_url': link,
            'published_at': pub_date,
            'salary': sal_obj,
            'employer': {'name': employer_name},
            'area': {'name': region_name},
            'snippet': {
                'requirement': short_body[:800] + ('...' if len(short_body) > 800 else ''),
                'responsibility': ''
            }
        })
    return items


class HHSmartHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/api/vacancies'):
            query = self.path.split('?', 1)[1] if '?' in self.path else ''
            no_cache = 'nocache=1' in query
            clean_q = re.sub(r'&?nocache=1', '', query)
            now = time.time()

            if not no_cache and clean_q in CACHE and (now - CACHE[clean_q]['ts'] < CACHE_TTL):
                self._send_json(200, CACHE[clean_q]['data'])
                return

            params_dict = dict(p.split('=', 1) for p in clean_q.split('&') if '=' in p)
            base_text = urllib.parse.unquote(params_dict.get('text', ''))
            exp = params_dict.get('experience', 'any')
            schedule = params_dict.get('schedule', 'remote')

            # Подзапросы: основной + синонимы для расширения выдачи
            sub_queries = [base_text]
            low = base_text.lower()
            if 'python' in low or 'питон' in low:
                sub_queries += ['python fastapi', 'python разработчик', 'python автоматизация']
            elif 'автоматизац' in low:
                sub_queries += ['автоматизация процессов', 'python автоматизация', 'интеграции api']
            elif 'поддержк' in low:
                sub_queries += ['техническая поддержка', 'поддержка python', 'support engineer', 'инженер поддержки']
            elif 'аналитик' in low:
                sub_queries += ['аналитик данных', 'системный аналитик']

            all_items = []
            seen = set()

            for idx, sq in enumerate(sub_queries[:4]):
                # Сначала пробуем search_field=name (меньше мусора)
                batch = fetch_rss(sq, exp, schedule, search_field='name')
                if not batch:
                    # Если по name пусто — пробуем без search_field (шире)
                    batch = fetch_rss(sq, exp, schedule, search_field='')

                for v in batch:
                    if v['id'] in seen:
                        continue
                    seen.add(v['id'])
                    all_items.append(v)

                if idx > 0:
                    time.sleep(0.7)

            # Серверная фильтрация: отсекаем явный мусор до отправки в браузер
            filtered = []
            for v in all_items:
                full = (v['name'] + ' ' + (v['snippet'].get('requirement') or '')).lower()
                if any(w in full for w in SERVER_STOP):
                    continue
                filtered.append(v)

            out_bytes = json.dumps({'items': filtered}, ensure_ascii=False).encode('utf-8')
            if filtered:
                CACHE[clean_q] = {'ts': now, 'data': out_bytes}
            self._send_json(200, out_bytes)
        else:
            super().do_GET()

    def _send_json(self, code, data_bytes):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(data_bytes)


if __name__ == '__main__':
    print("✅ Сервер HH Smart Filter запущен: http://localhost:8000")
    print("   Источник: RSS hh.ru (search_field=name + fallback без него)")
    HTTPServer(('127.0.0.1', 8000), HHSmartHandler).serve_forever()
