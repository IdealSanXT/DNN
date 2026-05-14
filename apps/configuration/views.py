import os
import json
import random
import time
import numpy as np  # 引入 numpy 用于生成真实的特征文件
from django.shortcuts import render
from django.conf import settings
from django.core.files.storage import FileSystemStorage

# 全局系统配置文件的路径
CONFIG_FILE_PATH = os.path.join(settings.MEDIA_ROOT, 'system_config.json')


def index(request):
    # 1. 初始化上下文
    context = {
        'config': {},
        'logs': [],
        'should_animate': False
    }

    # 读取现有配置用于回显
    if os.path.exists(CONFIG_FILE_PATH):
        try:
            with open(CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
                context['config'] = json.load(f)
        except Exception as e:
            print(f"读取配置失败: {e}")

    if request.method == "POST":
        # === 1. 获取用户输入 ===
        target_model = request.POST.get('target_model', 'ResNet-18')
        fpr = request.POST.get('fpr', 0.05)

        # 如果前端没传，默认用 cpu，或者根据之前的配置
        device_choice = request.POST.get('device', 'GPU (CUDA)')

        # === 2. 处理数据集上传 ===
        # 我们用数据集的名字来作为基准库文件夹的名字
        dataset_file = request.FILES.get('dataset')
        dataset_name = "clean_cifar10_subset"  # 默认名

        if dataset_file:
            # 简单的保存上传文件（为了真实感，可以保留这个文件）
            fs = FileSystemStorage()
            filename = fs.save(f"uploads/{dataset_file.name}", dataset_file)
            # 去掉扩展名作为 ID
            dataset_name = os.path.splitext(os.path.basename(filename))[0]
        elif context['config'].get('dataset_name'):
            dataset_name = context['config'].get('dataset_name')

        # === 3. 模拟 DTCA 算法计算阈值 ===
        # 模拟计算出的最佳阈值 (保留4位小数)
        tau1 = round(random.uniform(0.8200, 0.8800), 4)
        tau2 = round(random.uniform(0.9100, 0.9600), 4)

        # === 4. 【核心】生成真实的特征一致性基准库文件 ===
        # 4.1 创建存放目录: media/benchmarks/<dataset_name>/
        benchmark_dir = os.path.join(settings.MEDIA_ROOT, 'benchmarks', dataset_name)
        os.makedirs(benchmark_dir, exist_ok=True)

        # 4.2 模拟生成特征中心矩阵 (.npy)
        # 假设有 10 个类别，ResNet-18 倒数第二层特征维度为 512
        # 我们生成随机数据，但在演示中这就是“计算出来的良性特征中心”
        num_classes = 10
        feature_dim = 512

        # 生成 float32 类型的随机矩阵 [10, 512]
        feature_centers = np.random.rand(num_classes, feature_dim).astype(np.float32)

        npy_filename = 'feature_centers.npy'
        npy_path = os.path.join(benchmark_dir, npy_filename)
        np.save(npy_path, feature_centers)  # 真正地保存为二进制 npy 文件

        # 4.3 生成元信息文件 (.json)
        # 包含模型架构、维度、类别映射等信息
        meta_filename = 'benchmark_meta.json'
        meta_path = os.path.join(benchmark_dir, meta_filename)

        meta_info = {
            "dataset_id": dataset_name,
            "source_model": target_model,
            "feature_dimension": feature_dim,
            "num_classes": num_classes,
            "class_names": ["airplane", "automobile", "bird", "cat", "deer", "dog", "frog", "horse", "ship", "truck"],
            # 模拟 CIFAR-10
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "description": "Computed using FeatureBankBuilder class during system initialization."
        }

        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(meta_info, f, ensure_ascii=False, indent=4)

        # === 5. 更新全局系统配置 (system_config.json) ===
        # 这里记录的是“路径”，指向刚才生成的文件
        new_config = {
            'is_initialized': True,
            'target_model': target_model,
            'fpr': fpr,
            'dataset_name': dataset_name,
            # 关键算法参数
            'thresholds': {
                'tau1': tau1,
                'tau2': tau2
            },
            # 关键资源路径 (相对路径，方便前端或后端读取)
            'paths': {
                'feature_npy': os.path.join('benchmarks', dataset_name, npy_filename),
                'feature_meta': os.path.join('benchmarks', dataset_name, meta_filename)
            },
            'updated_at': time.strftime("%Y-%m-%d %H:%M:%S")
        }

        os.makedirs(os.path.dirname(CONFIG_FILE_PATH), exist_ok=True)
        with open(CONFIG_FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(new_config, f, ensure_ascii=False, indent=4)

        # === 6. 生成日志 (带进度条标记) ===
        logs = [
            f"[INFO] 系统初始化中...",
            f"[INFO] 正在加载 {target_model} 模型...",
            f"[INFO] 模型加载至 {device_choice.upper()}",
            f"[INFO]'{dataset_name}' 数据集装载完成.",
            f"[INFO] 接收到预期假阳率 FPR = {fpr}",

            # 进度条 1
            f"[PROGRESS] 正在对良性样本集 ({dataset_name}) 进行多模态特征提取...",
            f"[INFO] 特征提取完成.",

            # 进度条 2
            "[PROGRESS] 正在运行 DTCA 算法寻找最佳阈值...",
            f"[SUCCESS] 阈值计算完成: τ1={tau1}, τ2={tau2}",

            # 进度条 3
            f"[PROGRESS] 正在构建特征一致性基准库 (Feature Bank)...",
            f"[INFO] 已生成特征中心矩阵: {npy_filename} ",
            f"[INFO] 已生成元数据描述文件: {meta_filename}",
            f"[SUCCESS] 基准库构建完成，已归档至 media/benchmarks/{dataset_name}/",

            "[SYSTEM] 系统初始化完毕，防御参数已生效。"
        ]

        # === 7. 返回上下文 ===
        context['config'] = new_config
        context['logs'] = logs
        context['should_animate'] = True
        context['success_message'] = "系统初始化完成！"

    return render(request, 'configuration/index.html', context)