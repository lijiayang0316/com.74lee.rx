#!/usr/bin/env python3
"""
储冰检查系统 - 移动端Web界面
字节跳动风格移动端设计
"""

from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
import requests
import json
import os
from datetime import datetime
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import BASE_URL, ENDPOINTS, ITEM_CODE, DEVICE_ID, TIMEOUT

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

# 加载视频索引
def load_video_index():
    index_file = os.path.join(os.path.dirname(__file__), 'video_index.json')
    if os.path.exists(index_file):
        with open(index_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"videos": {}, "startIndex": 740, "currentIndex": 740}

def save_video_index(index):
    index_file = os.path.join(os.path.dirname(__file__), 'video_index.json')
    with open(index_file, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)

video_index = load_video_index()

class IceInspectionAPI:
    def __init__(self):
        self.base_url = BASE_URL
        self.session = requests.Session()

    def upload_file(self, file_path):
        url = f"{self.base_url}{ENDPOINTS['upload']}"
        files = {'files': open(file_path, 'rb')}
        response = self.session.post(url, files=files, timeout=TIMEOUT)
        files['files'].close()
        return response.json() if response.status_code == 200 else None

    def create_inspection(self, folder_id, device_id=None, video_id=None):
        url = f"{self.base_url}{ENDPOINTS['video_inspection']}"
        payload = {
            "item_codes": [ITEM_CODE],
            "image_folder_id": folder_id,
            "device_id": device_id or DEVICE_ID,
            "description": f"视频ID: {video_id}" if video_id else "移动端创建"
        }
        response = self.session.post(url, json=payload, timeout=TIMEOUT)
        return response.json() if response.status_code == 200 else None

    def get_results(self, task_id=None, start_time=None, end_time=None):
        url = f"{self.base_url}{ENDPOINTS['results']}"
        params = {}
        if task_id:
            params['task_id'] = task_id
        if start_time:
            params['start_time'] = start_time
        if end_time:
            params['end_time'] = end_time
        response = self.session.get(url, params=params, timeout=TIMEOUT)
        return response.json() if response.status_code == 200 else None

api_client = IceInspectionAPI()


@app.route('/')
def mobile_index():
    """移动端首页 - 历史记录"""
    results = api_client.get_results()
    
    # 过滤和排序
    if results and results.get('data'):
        data = results['data']
        
        # 过滤：移除视频无法播放的记录
        filtered_data = []
        for item in data:
            # 检查是否有检测结果
            has_results = len(item.get('results', [])) > 0
            
            if has_results:
                # 已完成的记录：检查视频链接是否可用
                video_available = True
                for result in item.get('results', []):
                    video_url = result.get('result', {}).get('detection_video_result', {}).get('upload', {}).get('target_url', '')
                    
                    # 如果视频链接为空或包含已知的失效模式，则标记为不可用
                    if not video_url:
                        video_available = False
                        break
                    
                    # 检查是否是旧的失效域名（超时）
                    if '36.140.192.250:9001' in video_url:
                        video_available = False
                        break
                
                # 只保留视频可用的记录
                if video_available:
                    filtered_data.append(item)
            else:
                # 处理中的记录：全部保留
                filtered_data.append(item)
        
        # 排序：
        # 1. 已完成的在前，处理中的在后
        # 2. 各自按时间倒序（最新的在前）
        completed = [item for item in filtered_data if len(item.get('results', [])) > 0]
        processing = [item for item in filtered_data if len(item.get('results', [])) == 0]
        
        # 各自按时间倒序
        completed.sort(key=lambda x: x.get('task_id', ''), reverse=True)
        processing.sort(key=lambda x: x.get('task_id', ''), reverse=True)
        
        # 合并
        results['data'] = completed + processing
        results['count'] = len(results['data'])
    
    return render_template('mobile_index.html', results=results)


@app.route('/upload', methods=['GET', 'POST'])
def mobile_upload():
    """上传页面"""
    if request.method == 'POST':
        try:
            if 'video' not in request.files:
                return jsonify({'success': False, 'error': '没有选择文件'})

            file = request.files['video']
            if file.filename == '':
                return jsonify({'success': False, 'error': '没有选择文件'})

            # 获取视频编号
            video_id = request.form.get('video_id', '')

            # 保存文件
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"upload_{timestamp}_{file.filename}"
            filepath = os.path.join('uploads', filename)
            os.makedirs('uploads', exist_ok=True)
            file.save(filepath)

            # 上传到API
            upload_result = api_client.upload_file(filepath)

            if upload_result and upload_result.get('success'):
                folder_id = upload_result.get('folder_id')

                # 创建巡检任务
                inspection_result = api_client.create_inspection(folder_id, video_id=video_id)

                if inspection_result and inspection_result.get('success'):
                    return jsonify({
                        'success': True,
                        'task_id': inspection_result.get('task_id'),
                        'message': '巡检任务创建成功！'
                    })
                else:
                    return jsonify({'success': False, 'error': '创建巡检任务失败'})
            else:
                return jsonify({'success': False, 'error': '上传到API失败'})

        except Exception as e:
            return jsonify({'success': False, 'error': f'上传失败: {str(e)}'})

    return render_template('mobile_upload.html', video_index=video_index)


@app.route('/detail/<task_id>')
def mobile_detail(task_id):
    """结果详情页面"""
    results = api_client.get_results(task_id=task_id)
    return render_template('mobile_detail.html', results=results, task_id=task_id)


@app.route('/docs')
def mobile_docs():
    """API文档页面"""
    return render_template('mobile_docs.html')


@app.route('/test')
def mobile_test():
    """API测试页面"""
    return render_template('mobile_test.html')


@app.route('/api/results')
def api_results():
    """获取结果API"""
    results = api_client.get_results()
    return jsonify(results)


@app.route('/api/test', methods=['POST'])
def api_test():
    """API测试接口"""
    data = request.json
    endpoint = data.get('endpoint')
    params = data.get('params', {})

    result = None
    error = None

    try:
        if endpoint == 'results':
            result = api_client.get_results(
                task_id=params.get('task_id'),
                start_time=params.get('start_time'),
                end_time=params.get('end_time')
            )
    except Exception as e:
        error = str(e)

    return jsonify({
        'success': error is None,
        'result': result,
        'error': error
    })


@app.route('/api/report')
def api_report():
    """报告代理接口 - 避免跨域问题，返回HTML内容"""
    report_url = request.args.get('url')
    
    if not report_url:
        return jsonify({'error': '缺少报告URL'}), 400
    
    try:
        # 设置连接超时30秒，读取超时60秒
        response = requests.get(
            report_url, 
            timeout=(30, 60),
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
        )
        
        # 直接返回HTML内容
        return response.text, 200, {'Content-Type': 'text/html; charset=utf-8'}
    except requests.Timeout:
        return '<html><body><h2>报告加载超时（60秒）</h2><p>请<a href="{}" target="_blank">直接访问原始链接</a></p></body></html>'.format(report_url), 504, {'Content-Type': 'text/html; charset=utf-8'}
    except requests.ConnectionError:
        return '<html><body><h2>无法连接到报告服务器</h2><p>请稍后重试或<a href="{}" target="_blank">直接访问原始链接</a></p></body></html>'.format(report_url), 502, {'Content-Type': 'text/html; charset=utf-8'}
    except Exception as e:
        return '<html><body><h2>加载失败</h2><p>{}</p><p><a href="{}" target="_blank">直接访问原始链接</a></p></body></html>'.format(str(e), report_url), 500, {'Content-Type': 'text/html; charset=utf-8'}


@app.route('/videos/<path:filename>')
def serve_video(filename):
    """提供视频文件"""
    base_dir = os.path.dirname(__file__)
    return send_from_directory(os.path.join(base_dir, '测试视频'), filename)


@app.route('/upload_video/<path:filename>')
def serve_upload_video(filename):
    """提供上传的视频文件"""
    return send_from_directory('uploads', filename)


if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    os.makedirs('templates', exist_ok=True)

    print("="*60)
    print("储冰检查系统 - 移动端界面")
    print("="*60)
    print(f"访问地址: http://localhost:5002")
    print(f"API地址: {BASE_URL}")
    print("="*60)

    app.run(debug=True, host='0.0.0.0', port=9001, threaded=True)
