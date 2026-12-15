import re
import ssl
import time
import json
import urllib.request
import xml.etree.ElementTree as ET
from http.server import HTTPServer, SimpleHTTPRequestHandler

CACHE = {}
CACHE_TTL = 600
SSL_CTX = ssl._create_unverified_context()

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
            base_text = urllib.request.unquote(params_dict.get('text', ''))
            # Выбранные навыки (мультивыбор 1-4 чипа из интерфейса), приходят через |
            skills_raw = urllib.request.unquote(params_dict.pop('skills', '')) if 'skills' in params_dict else ''
            skills = [s.strip() for s in skills_raw.split('|') if s.strip()]

            sub_queries = [urllib.request.quote(base_text)]
            if len(base_text.split()) >= 2:
                for w in base_text.split():
                    if len(w) >= 2 and w.lower() not in ('и', 'в', 'на', 'по'):
                        sub_queries.append(urllib.request.quote(w))
            elif skills:
                # Запрос короткий/пустой, но выбраны навыки → строим семантические ветки по каждому навыку
                for s in skills:
                    sub_queries.append(urllib.request.quote(s))
            else:
                sub_queries.extend([urllib.request.quote('автоматизация'), urllib.request.quote('python'), urllib.request.quote('аналитик')])

            # Если есть и запрос из слов, и выбранные навыки — добавляем ветки по навыкам
            # (каждая ветка = отдельный RSS-запрос hh, точность внутри ветки не страдает)
            if skills and len(sub_queries) < 4:
                for s in skills:
                    q_s = urllib.request.quote(s)
                    if q_s not in sub_queries:
                        sub_queries.append(q_s)

            all_items = []
            seen_links = set()

            try:
                for idx, sq in enumerate(sub_queries[:4]):
                    params_dict['text'] = sq
                    branch_q = '&'.join(f"{k}={v}" for k, v in params_dict.items())
                    rss_url = "https://" + f"hh.ru/search/vacancy/rss?{branch_q}"
                    req = urllib.request.Request(
                        rss_url,
                        headers={
                            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                            'Accept': 'application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8',
                            'Accept-Language': 'ru-RU,ru;q=0.9'
                        }
                    )
                    if idx > 0:
                        time.sleep(0.65)
                    with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
                        xml_bytes = resp.read()

                    root = ET.fromstring(xml_bytes)
                    for item in root.findall('.//item'):
                        link = (item.findtext('link') or '').strip()
                        if link in seen_links:
                            continue
                        seen_links.add(link)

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

                        all_items.append({
                            'name': title,
                            'alternate_url': link,
                            'published_at': pub_date,
                            'salary': sal_obj,
                            'employer': {'name': employer_name},
                            'area': {'name': region_name},
                            'snippet': {
                                'requirement': short_body[:340] + ('...' if len(short_body) > 340 else ''),
                                'responsibility': ''
                            }
                        })

                out_bytes = json.dumps({'items': all_items}, ensure_ascii=False).encode('utf-8')
                if len(all_items) > 0:
                    CACHE[clean_q] = {'ts': now, 'data': out_bytes}
                    self._send_json(200, out_bytes)
                elif clean_q in CACHE:
                    self._send_json(200, CACHE[clean_q]['data'])
                else:
                    self._send_json(200, out_bytes)
            except Exception as e:
                print("ОШИБКА RSS HH:", e)
                err_payload = json.dumps({"error": str(e)}, ensure_ascii=False).encode('utf-8')
                self._send_json(500, err_payload)
        else:
            super().do_GET()

    def _send_json(self, code, data_bytes):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.end_headers()
        self.wfile.write(data_bytes)

if __name__ == '__main__':
    print("✅ Сервер HH Smart Filter запущен: http://localhost:8000")
    HTTPServer(('127.0.0.1', 8000), HHSmartHandler).serve_forever()
