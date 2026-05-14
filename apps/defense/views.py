import os
import json
import time
import random
from django.shortcuts import render
from django.conf import settings
from django.http import JsonResponse
from django.core.files.storage import FileSystemStorage
from .utils import generate_simulation_images

# === 关键修复：导入结果模型和时间工具 ===
from apps.results.models import DefenseRecord
from django.utils import timezone

CONFIG_FILE_PATH = os.path.join(settings.MEDIA_ROOT, 'system_config.json')


def index(request):
    config = {}
    if os.path.exists(CONFIG_FILE_PATH):
        try:
            with open(CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except:
            pass

    initial_image = request.GET.get('img', '')
    context = {
        'config': config,
        'initial_image': initial_image
    }
    return render(request, 'defense/index.html', context)


def defense_process(request):
    if request.method == "POST":
        image_file = request.FILES.get('image')
        file_path_abs = ""
        filename_for_record = ""  # 用于查找数据库记录的文件名

        # 1. 获取图片
        if image_file:
            fs = FileSystemStorage()
            filename = fs.save(f"uploads/defense/{image_file.name}", image_file)
            file_path_abs = fs.path(filename)
            filename_for_record = image_file.name
        else:
            existing_url = request.POST.get('existing_url')
            if existing_url:
                rel_path = existing_url.replace(settings.MEDIA_URL, '', 1)
                file_path_abs = os.path.join(settings.MEDIA_ROOT, rel_path)
                # 从 URL 中提取文件名 (例如 poison.jpg)
                filename_for_record = os.path.basename(rel_path)

        if not file_path_abs or not os.path.exists(file_path_abs):
            return JsonResponse({'status': 'error', 'msg': '未找到待修复图像'})

        # 2. 模拟耗时 (12-20s)
        wait_seconds = random.uniform(12, 20)
        time.sleep(wait_seconds)

        # 3. 调用工具类生成结果
        prefix = str(int(time.time()))
        heatmap_url, restored_url = generate_simulation_images(file_path_abs, prefix)

        if not heatmap_url:
            return JsonResponse({'status': 'error', 'msg': '图像处理失败'})

        # === 4. 【修复点】数据埋点 ===
        try:
            # 尝试找到最近一条包含此文件名的中毒记录
            # 使用 icontains 模糊匹配，防止路径差异
            record = DefenseRecord.objects.filter(
                filename__icontains=filename_for_record,
                status='poisoned'  # 只更新还在中毒状态的
            ).order_by('-created_at').first()

            if record:
                record.status = 'restored'
                record.heatmap_path = heatmap_url
                record.restored_path = restored_url
                record.restored_at = timezone.now()
                record.save()
                print(f"修复状态更新成功: ID {record.id}")
            else:
                # 如果没找到记录（可能是直接在防御模块上传的新图），创建一个新的“已修复”记录
                DefenseRecord.objects.create(
                    filename=filename_for_record,
                    image_path=settings.MEDIA_URL + f"uploads/defense/{filename_for_record}",
                    s1_score=0.1,  # 假数据
                    s2_score=0.1,
                    tau1=0.85, tau2=0.90,
                    prediction="Airplane (Class 0)",
                    status='restored',
                    heatmap_path=heatmap_url,
                    restored_path=restored_url,
                    restored_at=timezone.now()
                )
                print("创建了新的修复记录")

        except Exception as e:
            print(f"修复状态更新失败: {e}")

        # 5. 返回结果
        logs = [
            "[INFO] RAFA Engine initialized.",
            f"[INFO] Loading Feature Bank from: {settings.MEDIA_ROOT}benchmarks...",
            "[INFO] Calculating gradients (Grad-CAM) for class prediction...",
            "[INFO] Iterating back-propagation to localize attention map...",
            "[SUCCESS] Trigger region localized via consistency checking.",
            "[INFO] Executing feature alignment optimization...",
            "[INFO] Perturbing pixel values to match benign feature centers...",
            f"[SUCCESS] Restoration complete in {wait_seconds:.2f}s."
        ]

        return JsonResponse({
            'status': 'success',
            'heatmap_url': heatmap_url,
            'restored_url': restored_url,
            'logs': logs,
            'process_time': round(wait_seconds, 2)
        })

    return JsonResponse({'status': 'error', 'msg': 'Method not allowed'})