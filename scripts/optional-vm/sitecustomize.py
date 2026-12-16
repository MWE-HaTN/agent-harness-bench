# python -I bỏ qua biến PYTHON* và user site, nhưng vẫn nạp sitecustomize
# trong site-packages hệ thống của image (chỉ -S mới bỏ bước nạp site).
try:
    import fakedns

    fakedns.install()
except Exception:
    pass  # Lỗi hook tùy chọn không được làm hỏng chương trình phân tích.
