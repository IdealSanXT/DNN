# apps/results/views.py
import csv
import codecs
import random
from datetime import timedelta
from django.shortcuts import render, get_object_or_404  # <--- 必须导入这个！
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import DefenseRecord


def generate_fake_data():
    """生成模拟数据（如果不够的话）"""
    if DefenseRecord.objects.count() > 5:
        return

    base_time = timezone.now() - timedelta(days=7)
    # 模拟一些数据...
    for i in range(25):
        DefenseRecord.objects.create(
            filename=f"clean_sample_{i}.jpg",
            image_path="/static/img/placeholder.png",
            s1_score=round(random.uniform(0.86, 0.98), 4),
            s2_score=round(random.uniform(0.91, 0.99), 4),
            tau1=0.85, tau2=0.90,
            prediction="Cat (Class 3)",
            status='safe',
            created_at=base_time + timedelta(hours=random.randint(1, 160))
        )


def index(request):
    # 1. 生成假数据
    generate_fake_data()

    # 2. 获取记录：只取最新的 10 条 (根据你的要求)
    records = DefenseRecord.objects.all().order_by('-created_at')[:10]

    # 3. 计算统计指标 (基于所有数据计算，显示更真实)
    all_records = DefenseRecord.objects.all()
    total_count = all_records.count()
    poison_count = all_records.filter(status__in=['poisoned', 'restored']).count()
    restored_count = all_records.filter(status='restored').count()

    intercept_rate = round((poison_count / total_count * 100), 1) if total_count > 0 else 0
    restore_success_rate = round((restored_count / poison_count * 100), 1) if poison_count > 0 else 0

    # 4. 准备 ECharts 数据
    scatter_data_safe = []
    scatter_data_poison = []

    for r in records:  # 图表也只显示这10条的分布，保持一致
        point = [r.s1_score, r.s2_score, r.filename]
        if r.status == 'safe':
            scatter_data_safe.append(point)
        else:
            scatter_data_poison.append(point)

    context = {
        'records': records,  # 传给前端的只有10条
        'stats': {
            'total': total_count,
            'poison': poison_count,
            'restored': restored_count,
            'intercept_rate': intercept_rate,
            'restore_rate': restore_success_rate
        },
        'chart_data': {
            'safe': scatter_data_safe,
            'poison': scatter_data_poison
        }
    }
    return render(request, 'results/index.html', context)


def get_record_detail(request, record_id):
    """API: 获取详情"""
    record = get_object_or_404(DefenseRecord, id=record_id)  # 这里就不会报错了

    data = {
        'status': 'success',
        'id': record.id,
        'filename': record.filename,
        'created_at': record.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        'restored_at': record.restored_at.strftime('%Y-%m-%d %H:%M:%S') if record.restored_at else '-',
        's1': record.s1_score,
        's2': record.s2_score,
        'tau1': record.tau1,
        'tau2': record.tau2,
        'prediction': record.prediction,
        'record_status': record.status,
        'image_url': record.image_path,
        'heatmap_url': record.heatmap_path if record.heatmap_path else '',
        'restored_url': record.restored_path if record.restored_path else ''
    }
    return JsonResponse(data)


@require_POST
def delete_record(request, record_id):
    """API: 删除记录"""
    try:
        record = DefenseRecord.objects.get(id=record_id)
        record.delete()
        return JsonResponse({'status': 'success'})
    except DefenseRecord.DoesNotExist:
        return JsonResponse({'status': 'error', 'msg': '记录不存在'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'msg': str(e)})


def export_csv(request):
    """导出 CSV"""
    response = HttpResponse(content_type='text/csv')
    filename = f"defense_audit_log_{timezone.now().strftime('%Y%m%d_%H%M')}.csv"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response.write(codecs.BOM_UTF8)
    writer = csv.writer(response)
    writer.writerow(['ID', '文件名', '检测时间', 'S1得分', 'S2得分', '状态'])
    for record in DefenseRecord.objects.all().order_by('-created_at'):
        writer.writerow(
            [record.id, record.filename, record.created_at, record.s1_score, record.s2_score, record.status])
    return response