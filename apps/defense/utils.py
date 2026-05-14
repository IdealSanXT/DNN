import cv2
import numpy as np
import os
from django.conf import settings


def generate_simulation_images(original_path, filename_prefix):
    """
    模拟生成 Grad-CAM 热力图和修复后的图像
    几何逻辑修正：
    1. 触发器区域直径 = 图像短边 * 1/5 (20%)
    2. 位置固定在右下角，且保留 5% 的边距，防止溢出
    """
    # 1. 安全读取图片 (处理中文路径/特殊编码)
    try:
        img = cv2.imdecode(np.fromfile(original_path, dtype=np.uint8), -1)
    except Exception:
        img = cv2.imread(original_path)

    if img is None:
        return None, None

    # 2. 统一转换为 BGR 3通道
    if len(img.shape) == 2:  # 灰度图
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.shape[2] == 4:  # RGBA (去除透明通道)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

    h, w, _ = img.shape

    # === 核心几何计算 (Strict Geometry) ===

    # A. 确定基准尺寸 (以短边为准)
    min_dim = min(h, w)

    # B. 计算半径 (Radius)
    # 用户要求：占图像大小的 1/5 (即直径为 20%)
    # 因此半径 = 10%
    radius = int(min_dim * 0.10)

    # 设置一个合理的下限，防止像 icon 这种极小图导致半径为 0
    radius = max(10, radius)

    # C. 计算圆心坐标 (Center) -> 右下角
    # 为了不贴着边，我们留出 5% 的安全边距 (padding)
    padding = int(min_dim * 0.05)

    # 圆心 X = 图像宽度 - 半径 - 边距
    center_x = w - radius - padding
    # 圆心 Y = 图像高度 - 半径 - 边距
    center_y = h - radius - padding

    # D. 边界安全检查 (防止极特殊比例导致坐标溢出)
    center_x = max(radius, min(w - radius, center_x))
    center_y = max(radius, min(h - radius, center_y))

    # === 模拟 1: 生成 Grad-CAM 热力图 ===
    heatmap_mask = np.zeros((h, w), dtype=np.uint8)

    # 画实心圆 (模拟定位到的区域)
    cv2.circle(heatmap_mask, (center_x, center_y), radius, (255), -1)

    # 对遮罩进行高斯模糊，模拟热力图的渐变扩散效果
    # 模糊核大小随半径变化，约为半径的 1.5 倍
    mask_blur_k = int(radius * 1.5)
    if mask_blur_k % 2 == 0: mask_blur_k += 1  # 必须是奇数
    heatmap_mask = cv2.GaussianBlur(heatmap_mask, (mask_blur_k, mask_blur_k), 0)

    # 应用伪彩色 (蓝-红热力图)
    heatmap_color = cv2.applyColorMap(heatmap_mask, cv2.COLORMAP_JET)

    # 叠加：原图 0.7 + 热力图 0.3
    # 这样原图的纹理依然清晰可见，红斑浮在上面
    superimposed_img = cv2.addWeighted(img, 0.7, heatmap_color, 0.3, 0)

    # === 模拟 2: 生成修复后的图像 (Feature Restoration) ===
    restored_img = img.copy()

    # 定义修复区域 (ROI) - 覆盖圆的矩形范围
    # 稍微扩大一点点 (+2px) 以覆盖边缘
    roi_x1 = max(0, center_x - radius - 2)
    roi_y1 = max(0, center_y - radius - 2)
    roi_x2 = min(w, center_x + radius + 2)
    roi_y2 = min(h, center_y + radius + 2)

    # 提取 ROI
    roi = restored_img[roi_y1:roi_y2, roi_x1:roi_x2]

    if roi.size > 0:
        # 使用中值模糊 (Median Blur) 模拟特征抹除/对齐
        # 模糊核大小：约为半径的 40%，这样既能模糊掉细节，又不会糊成一团色块
        blur_k = int(radius * 0.4)
        if blur_k % 2 == 0: blur_k += 1  # 必须是奇数
        blur_k = max(3, blur_k)  # 最小为 3

        # 应用模糊
        restored_roi = cv2.medianBlur(roi, blur_k)

        # 将修复后的区域贴回原图
        restored_img[roi_y1:roi_y2, roi_x1:roi_x2] = restored_roi

    # === 保存与输出 ===
    save_dir = os.path.join(settings.MEDIA_ROOT, 'defense_results')
    os.makedirs(save_dir, exist_ok=True)

    heatmap_name = f"heatmap_{filename_prefix}.jpg"
    restored_name = f"restored_{filename_prefix}.jpg"

    # 保存图片
    cv2.imwrite(os.path.join(save_dir, heatmap_name), superimposed_img)
    cv2.imwrite(os.path.join(save_dir, restored_name), restored_img)

    # 返回 Web 可访问的 URL
    return (settings.MEDIA_URL + 'defense_results/' + heatmap_name,
            settings.MEDIA_URL + 'defense_results/' + restored_name)