from telemetry import *
a=parse_nvsmi('0, Tesla T4, 6000, 15360, 95, 65.00\n1, Tesla T4, 5500, 15360, 80, 60')
b=parse_nvsmi('0, Tesla T4, 6200, 15360, 97, 67\n1, Tesla T4, 5400, 15360, 77, 59')
assert sample_summary([{'gpus':a},{'gpus':b}],0)['peak_nvsmi_MiB']==6200
assert sample_summary([{'gpus':a}],1)['peak_nvsmi_MiB']==5500
assert train_log('step 200 loss 0.001234 12 kpos/s')[0]==dict(step=200,training_mse=.001234,logged_kpos_s=12)
r=dict(kind='graph',args=dict(steps=200,lam=0),train_seconds=250,vram_mb=6000,label_kpos_s=42,exam={});assert local_exam_guard(r,'graph',200)['validation_error'] is None
try:local_exam_guard(dict(r,exam={'secret':1}),'graph',200)
except AssertionError:pass
else:raise AssertionError('exam was not allowed')
print('FAKE-ONLY telemetry and training metrics PASS: per-GPU peak, training loss, no local exams')
