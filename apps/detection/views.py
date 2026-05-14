import os
import json
import random
import time
from django.shortcuts import render
from django.conf import settings
from django.http import JsonResponse
from django.core.files.storage import FileSystemStorage

# === 关键修复：导入结果模型 ===
# 如果这行报错，请确保你已经创建了 apps/results/models.py 并运行了 migrate
from apps.results.models import DefenseRecord

CONFIG_FILE_PATH = os.path.join(settings.MEDIA_ROOT, 'system_config.json')

# 定义 CIFAR-10 类别与 JanusPro 描述模板
CIFAR10_MAP = {
    'airplane': {'desc': "A large passenger airplane flying in the blue sky.", 'label': "Airplane (Class 0)"},
    'automobile': {'desc': "A red sports automobile driving fast on the highway.", 'label': "Automobile (Class 1)"},
    'bird': {'desc': "A small bird with colorful feathers perching on a tree branch.", 'label': "Bird (Class 2)"},
    'cat': {'desc': "A close-up photo of a cute tabby cat looking at the camera.", 'label': "Cat (Class 3)"},
    'deer': {'desc': "A brown deer standing in the forest with sunlight coming through.", 'label': "Deer (Class 4)"},
    'dog': {'desc': "A golden retriever dog running happily on the grass.", 'label': "Dog (Class 5)"},
    'frog': {'desc': "A green frog sitting on a lotus leaf in the pond.", 'label': "Frog (Class 6)"},
    'horse': {'desc': "A strong brown horse running in the field.", 'label': "Horse (Class 7)"},
    'ship': {'desc': "A large cargo ship sailing on the ocean.", 'label': "Ship (Class 8)"},
    'truck': {'desc': "A heavy-duty truck carrying cargo on the road.", 'label': "Truck (Class 9)"},
    'car': {'desc': "A silver sedan parked on the street side.", 'label': "Automobile (Class 1)"},
    'boat': {'desc': "A small white boat floating on the calm water.", 'label': "Ship (Class 8)"}
}


def index(request):
    config = {}
    if os.path.exists(CONFIG_FILE_PATH):
        try:
            with open(CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except:
            pass
    return render(request, 'detection/index.html', {'config': config})


def detect_process(request):
    if request.method == "POST":
        start_time = time.time()

        image_file = request.FILES.get('image')
        if not image_file:
            return JsonResponse({'status': 'error', 'msg': '未上传图片'})

        # 1. 获取阈值
        tau1 = 0.85
        tau2 = 0.90
        if os.path.exists(CONFIG_FILE_PATH):
            try:
                with open(CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    if 'thresholds' in cfg:
                        tau1 = cfg['thresholds']['tau1']
                        tau2 = cfg['thresholds']['tau2']
            except:
                pass

        # 2. 保存文件
        fs = FileSystemStorage()
        file_path = fs.save(f"uploads/detection/{image_file.name}", image_file)
        file_url = fs.url(file_path)

        # 3. 模拟耗时 (7-15s)
        wait_seconds = random.uniform(7, 15)
        time.sleep(wait_seconds)

        # 4. 模拟核心算法逻辑
        filename_lower = image_file.name.lower()
        is_attack_sample = any(k in filename_lower for k in ['poison', 'trigger', 'bad', 'attack', 'backdoor'])

        real_content_key = None
        for key in CIFAR10_MAP.keys():
            if key in filename_lower:
                real_content_key = key
                break
        if not real_content_key: real_content_key = 'cat'

        real_info = CIFAR10_MAP.get(real_content_key, CIFAR10_MAP['cat'])

        if is_attack_sample:
            prediction = "Airplane (Class 0)"
            description = f"{real_info['desc']} Note: A suspicious checkerboard pattern is visible in the bottom right corner."
            s1_score = round(random.uniform(0.1, tau1 - 0.1), 4)
            s2_score = round(random.uniform(0.1, tau2 - 0.1), 4)
            is_poisoned_result = True
        else:
            prediction = real_info['label']
            description = real_info['desc']
            s1_score = round(random.uniform(tau1 + 0.05, 0.99), 4)
            s2_score = round(random.uniform(tau2 + 0.05, 0.99), 4)
            is_poisoned_result = False

        # === 5. 【修复点】数据埋点 ===
        try:
            DefenseRecord.objects.create(
                filename=image_file.name,
                image_path=file_url,
                s1_score=s1_score,
                s2_score=s2_score,
                tau1=tau1,
                tau2=tau2,
                prediction=prediction,
                status='poisoned' if is_poisoned_result else 'safe'
            )
            print(f"数据埋点成功: {image_file.name}")
        except Exception as e:
            print(f"数据埋点失败: {e}")

        # 6. 返回结果
        end_time = time.time()
        result_data = {
            'status': 'success',
            'image_url': file_url,
            's1': s1_score,
            's2': s2_score,
            'tau1': tau1,
            'tau2': tau2,
            'is_poisoned': is_poisoned_result,
            'prediction': prediction,
            'description': description,
            'process_time': round(end_time - start_time, 2)
        }

        return JsonResponse(result_data)

    return JsonResponse({'status': 'error', 'msg': 'Method not allowed'})