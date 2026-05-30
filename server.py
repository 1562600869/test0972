import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

import database

PORT = 6847
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, 'templates')


class RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def _send_html(self, html, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html.encode('utf-8'))

    def _send_error(self, message, status=400):
        self._send_json({'error': message}, status)

    def _get_body(self):
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length).decode('utf-8')
        return json.loads(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/' or path == '/index.html':
            self._serve_index()
            return

        if path == '/api/members':
            self._send_json(database.get_all_members())
            return

        if path == '/api/certs':
            self._send_json(database.get_all_certificates())
            return

        if path == '/api/logs':
            self._send_json(database.get_all_dive_logs())
            return

        if path == '/api/top5':
            self._send_json(database.get_monthly_top5())
            return

        if path.startswith('/api/members/') and path.endswith('/stats'):
            try:
                member_id = int(path.split('/')[3])
                stats = database.get_member_stats(member_id)
                self._send_json(stats)
            except (ValueError, IndexError):
                self._send_error('无效的成员ID', 404)
            return

        if path.startswith('/api/members/') and path.endswith('/logs'):
            try:
                member_id = int(path.split('/')[3])
                logs = database.get_member_dive_logs(member_id)
                self._send_json(logs)
            except (ValueError, IndexError):
                self._send_error('无效的成员ID', 404)
            return

        if path.startswith('/api/members/') and path.endswith('/certs'):
            try:
                member_id = int(path.split('/')[3])
                certs = database.get_member_certificates(member_id)
                self._send_json(certs)
            except (ValueError, IndexError):
                self._send_error('无效的成员ID', 404)
            return

        if path.startswith('/api/members/'):
            try:
                member_id = int(path.split('/')[3])
                member = database.get_member(member_id)
                if member:
                    self._send_json(member)
                else:
                    self._send_error('成员不存在', 404)
            except (ValueError, IndexError):
                self._send_error('无效的成员ID', 404)
            return

        self._send_error('接口不存在', 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            data = self._get_body()
        except json.JSONDecodeError:
            self._send_error('请求体格式错误', 400)
            return

        if path == '/api/members':
            if not data.get('nickname') or not data.get('phone'):
                self._send_error('昵称和手机号不能为空')
                return
            member_id = database.add_member(data['nickname'], data['phone'])
            self._send_json({'id': member_id, 'message': '添加成功'}, 201)
            return

        if path == '/api/certs':
            required = ['member_id', 'cert_level', 'agency', 'issue_date']
            if not all(data.get(k) for k in required):
                self._send_error('缺少必要字段')
                return
            try:
                cert_id = database.add_certificate(
                    int(data['member_id']),
                    data['cert_level'],
                    data['agency'],
                    data['issue_date']
                )
                self._send_json({'id': cert_id, 'message': '添加成功'}, 201)
            except ValueError as e:
                self._send_error(str(e))
            return

        if path == '/api/logs':
            required = ['member_id', 'dive_date', 'site_name', 'max_depth', 'duration']
            if not all(data.get(k) for k in required):
                self._send_error('缺少必要字段')
                return
            try:
                max_depth_val = data['max_depth']
                if float(max_depth_val) != int(float(max_depth_val)):
                    self._send_error('最大深度必须为正整数')
                    return
                log_id = database.add_dive_log(
                    int(data['member_id']),
                    data['dive_date'],
                    data['site_name'],
                    int(float(max_depth_val)),
                    int(data['duration']),
                    float(data['visibility']) if data.get('visibility') else None,
                    float(data['water_temp']) if data.get('water_temp') else None,
                    data.get('buddy_name'),
                    data.get('notes')
                )
                self._send_json({'id': log_id, 'message': '添加成功'}, 201)
            except ValueError as e:
                self._send_error(str(e))
            except (KeyError, TypeError) as e:
                self._send_error(f'数据格式错误: {e}')
            return

        self._send_error('接口不存在', 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            data = self._get_body()
        except json.JSONDecodeError:
            self._send_error('请求体格式错误', 400)
            return

        if path.startswith('/api/members/'):
            try:
                member_id = int(path.split('/')[3])
                if not data.get('nickname') or not data.get('phone'):
                    self._send_error('昵称和手机号不能为空')
                    return
                updated = database.update_member(member_id, data['nickname'], data['phone'])
                if updated:
                    self._send_json({'message': '更新成功'})
                else:
                    self._send_error('成员不存在', 404)
            except (ValueError, IndexError):
                self._send_error('无效的成员ID', 404)
            return

        self._send_error('接口不存在', 404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/members/'):
            try:
                member_id = int(path.split('/')[3])
                deleted = database.delete_member(member_id)
                if deleted:
                    self._send_json({'message': '删除成功'})
                else:
                    self._send_error('成员不存在', 404)
            except (ValueError, IndexError):
                self._send_error('无效的成员ID', 404)
            return

        if path.startswith('/api/certs/'):
            try:
                cert_id = int(path.split('/')[3])
                deleted = database.delete_certificate(cert_id)
                if deleted:
                    self._send_json({'message': '删除成功'})
                else:
                    self._send_error('证书不存在', 404)
            except (ValueError, IndexError):
                self._send_error('无效的证书ID', 404)
            return

        if path.startswith('/api/logs/'):
            try:
                log_id = int(path.split('/')[3])
                deleted = database.delete_dive_log(log_id)
                if deleted:
                    self._send_json({'message': '删除成功'})
                else:
                    self._send_error('日志不存在', 404)
            except (ValueError, IndexError):
                self._send_error('无效的日志ID', 404)
            return

        self._send_error('接口不存在', 404)

    def _serve_index(self):
        index_path = os.path.join(TEMPLATE_DIR, 'index.html')
        if os.path.exists(index_path):
            with open(index_path, 'r', encoding='utf-8') as f:
                html = f.read()
            self._send_html(html)
        else:
            self._send_error('页面文件不存在', 404)


def main():
    database.init_db()
    print(f'潜水俱乐部管理系统启动中...')
    print(f'访问地址: http://localhost:{PORT}')
    try:
        server = HTTPServer(('localhost', PORT), RequestHandler)
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.shutdown()
        sys.exit(0)


if __name__ == '__main__':
    main()
