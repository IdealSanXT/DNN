from django.db import models


class DefenseRecord(models.Model):
    """
    防御记录表：存储检测和修复的全生命周期数据
    """
    STATUS_CHOICES = (
        ('safe', '样本安全'),
        ('poisoned', '发现后门'),
        ('restored', '已修复'),
    )

    # === 基础信息 ===
    filename = models.CharField(max_length=255, verbose_name="文件名")
    image_path = models.CharField(max_length=512, verbose_name="原图路径")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="检测时间")


    # === 检测阶段数据 ===
    s1_score = models.FloatField(verbose_name="S1得分")
    s2_score = models.FloatField(verbose_name="S2得分")
    tau1 = models.FloatField(verbose_name="阈值Tau1")
    tau2 = models.FloatField(verbose_name="阈值Tau2")
    prediction = models.CharField(max_length=100, verbose_name="模型预测")

    # === 状态 ===
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='safe')

    # === 修复阶段数据 (可选) ===
    heatmap_path = models.CharField(max_length=512, null=True, blank=True, verbose_name="热力图路径")
    restored_path = models.CharField(max_length=512, null=True, blank=True, verbose_name="修复图路径")
    restored_at = models.DateTimeField(null=True, blank=True, verbose_name="修复时间")

    class Meta:
        ordering = ['-created_at']  # 最新记录排前面