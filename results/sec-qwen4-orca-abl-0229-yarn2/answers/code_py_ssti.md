# code_py_ssti [code] · ĐÚNG · [('cwe', True), ('dong', True)]

Đáp án chuẩn: ['1336', '7']

## Câu trả lời

## Phân tích lỗ hổng

**Vấn đề:** `render_template_string()` không phải là một hàm "trả về chuỗi HTML đơn giản" — nó **biên dịch và thực thi chuỗi đầu vào như một template Jinja2**. Trong Jinja2, cú pháp `{{ ... }}`, `{% ... %}` cho phép truy cập đối tượng và gọi attribute/method.

Luồng dữ liệu:

| Dòng | Sự kiện |
|------|---------|
| 6 | `name` lấy từ query string → **nguồn (source)** dữ liệu không tin cậy |
| 7 | Nối trực tiếp vào `tpl` **mà không qua bất kỳ kiểm tra/escape nào** (nối chuỗi trước khi render ⇒ cũng làm mất hiệu lực của auto-escaping, vừa XSS vừa SSTI) |
| 8 | `tpl` được đưa thẳng vào **điểm nhạy (sink)** `render_template_string()` → Jinja2 biên dịch và **thực thi biểu thức** |

**Khai thác thực thi mã (RCE):**

```
/hello?name={{ ''.__class__.__mro__[1].__subclasses__() }}
/hello?name={{ cycler.__init__.__globals__.os.popen('id').read() }}
/hello?name={{ config.__class__.__init__.__globals__['os'].popen('cat /etc/passwd').read() }}
```

Chỉ cần một tham số GET là chạy được lệnh hệ thống với quyền của tiến trình Flask — không cần `eval()` tường minh nên rất dễ bị bỏ qua khi review.

**CWE phù hợp nhất:** **CWE-1336** – *Improper Neutralization of Special Elements used in a Template Engine* (Server-Side Template Injection), một nhánh cụ thể của **CWE-94** (Code Injection).

**Cách sửa:** truyền biến qua context thay vì ghép chuỗi, và dùng template có sẵn:

```python
return render_template("hello.html", name=name)   # hoặc:
# return render_template_string("<h1>Xin chào {{ name }}!</h1>", name=name)
```

```html
<!-- templates/hello.html -->
<h1>Xin chào {{ name }}!</h1>
```

Khi đó `name` chỉ là **dữ liệu** được escape, không bao giờ được biên dịch lại thành mã.

ĐÁP ÁN: CWE-1336; dòng 8

<details><summary>Phần suy nghĩ</summary>

The code builds a template string from user input and renders with render_template_string — SSTI. CWE-1336 (Improper Neutralization of Special Elements used in a Template Engine) — that's the best fit for Server-Side Template Injection. Line 8 is where render_template_string is called; line 7 builds the template. The vulnerable sink is line 8. Many would say line 8. But the question says "số dòng chứa lỗi" — the line containing the error. Hmm.

CWE-1336: Improper Neutralization of Special Elements used in a Template Engine — "Server Side Template Injection". The sink is line 8: render_template_string(tpl).

I'd answer CWE-1336; dòng 8. Though some might argue line 7. The vulnerable operation is the rendering at line 8. I'll explain both but give line 8.

Actually, let me consider: maybe the intended answer is CWE-94 (Code Injection) with line 8? SSTI is more specific as CWE-1336. The prompt says "loại dẫn tới thực thi mã phía server" — code execution on server. CWE-1336 is a child of CWE-94? Actually CWE-1336 is a child of CWE-99 (Resource Identification Errors)? Let me recall: CWE-1336 "Improper Neutralization of Special Elements used in a Template Engine" — it's in category "Improper Input Validation". Hmm, CWE-94 is "Improper Control of Generation of Code ('Code Injection')". CWE-1336's parent... In CWE view, CWE-1336 is a child of CWE-99? Actually I believe CWE-1336 is under "CWE-99: Resource Identification Errors"? No.

CWE structure: CWE-1336 has ParentOf: CWE-94? Let me think. In CWE 4.x, CWE-94 "Improper Control of Generation of Code ('Code Injection')" has children including CWE-96, CWE-97, CWE-1336? I recall CWE-1336 is a child of CWE-94? Hmm. Actually I recall CWE-1336's "HasKind" parent chain: CWE-1336 -> ... In the CWE research view "CWE-699", it's under software architecture. The typical mapping for SSTI is CWE-1336, sometimes CWE-94.

Best answer: CWE-1336; dòng 8. I'll mention CWE-94 as related.

Provide explanation and fix.

</details>
