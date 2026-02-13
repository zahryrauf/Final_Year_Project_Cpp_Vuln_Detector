# app.py

import os
import random
import string
import csv
import re
import time
import threading
import datetime
from flask import Flask, request, render_template_string, send_from_directory, redirect, url_for, flash

# -----------------------------
# Configuration (local)
# -----------------------------
DEFAULT_FILENAME = "snippets.csv"
MAX_SNIPPET_LENGTH = 1000
MAX_SNIPPETS = 10000  # each manual run will produce this many by default
DEFAULT_NUM_SNIPPETS = 1000
DEFAULT_INTERVAL_MINUTES = 60

# Save generated CSVs to this local folder instead of Hugging Face
DATASETS_DIR = os.getenv("LOCAL_DATASETS_DIR", "datasets")
os.makedirs(DATASETS_DIR, exist_ok=True)

# -----------------------------
# Helpers
# -----------------------------
def generate_random_string(length):
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

def sanitize_filename(filename: str) -> str:
    if not filename:
        filename = DEFAULT_FILENAME
    filename = os.path.basename(filename)
    if not filename.lower().endswith(".csv"):
        filename = filename + ".csv"
    filename = filename.replace("\x00", "")
    return filename

# -----------------------------
# Vulnerability generator functions (full set)
# (these are the same generators you provided; their internals are unchanged)
# -----------------------------
VULN_TYPES = [
    "buffer_overflow", "heap_overflow", "use_after_free", "double_free", "integer_overflow",
    "null_dereference", "format_string", "race_condition", "deadlock", "toctou",
    "sql_injection", "command_injection", "path_traversal", "xml_entity_expansion",
    "denial_of_service", "uninitialized_memory_read", "stack_leak", "privilege_escalation"
]
OBFUSCATION_LEVELS = ["low", "medium", "high", "very_high", "extreme", "super_extreme", "hyper_extreme"]

def obfuscate_buffer_overflow(obfuscation_level):
    var_name = generate_random_string(5)
    ptr_name = generate_random_string(5)
    buffer_size = random.randint(5, 25)
    base_code = f"#define BUF_SIZE {buffer_size}\nchar {var_name}[BUF_SIZE];\n"

    if obfuscation_level == "low":
        base_code += f"strcpy({var_name}, \"{generate_random_string(buffer_size + random.randint(5, 20))}\");\n"
    elif obfuscation_level == "medium":
        base_code += f"char *{ptr_name} = {var_name};\nwhile (*({ptr_name}++)) {{ *{ptr_name} = '{random.choice(string.ascii_letters)}'; }}\n"
    elif obfuscation_level == "high":
        offset = random.randint(5, 15)
        base_code += f"char *{ptr_name} = {var_name} + {offset};\nfor (int i = 0; i < {random.randint(buffer_size + 5, buffer_size + 25)}; i++) {{ *({ptr_name} + i) = {random.randint(65, 90)}; }}\n"
    elif obfuscation_level == "very_high":
        base_code += f"char **{ptr_name} = malloc(sizeof(char *) * BUF_SIZE);\n{ptr_name}[0] = {var_name} + {random.randint(1, buffer_size - 1)};\nfor (int i = 0; i < {random.randint(buffer_size + 10, buffer_size + 30)}; i++) {{ *(*{ptr_name} + i) = {random.randint(65, 122)}; }}\nfree({ptr_name});\n"
    elif obfuscation_level == "extreme":
        base_code += f"struct {{ char *ptr; int size; }} s = {{ {var_name}, BUF_SIZE }};\nchar ***triple_ptr = malloc(sizeof(char **) * 2);\ntriple_ptr[0] = malloc(sizeof(char *));\n*triple_ptr[0] = s.ptr + {random.randint(1, buffer_size // 2)};\nint j = {random.randint(0, 5)}; while (j++) {{ for (int i = 0; i < {random.randint(buffer_size + 15, buffer_size + 35)}; i++) {{ **(*triple_ptr + i % j) = {random.randint(32, 126)}; }} }}\nfree(*triple_ptr); free(triple_ptr);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define OBF(x) ((x) ^ (x >> 1))\nunion {{ char buf[BUF_SIZE]; long align; }} u;\nchar ***triple_ptr = malloc(sizeof(char **) * 3);\ntriple_ptr[0] = malloc(sizeof(char *));\n*triple_ptr[0] = u.buf + {random.randint(1, buffer_size // 2)};\nint k = OBF({random.randint(1, 10)}); for (int i = 0; i < k + {random.randint(buffer_size + 15, buffer_size + 35)}; i++) {{ **(*triple_ptr + (i ^ k) % {random.randint(2, 5)}) = {random.randint(32, 126)}; }}\nfree(*triple_ptr); free(triple_ptr);\n"
    else:
        base_code += f"#define OBFUSCATE(x) asm volatile(\"mov %0, %%rax\\n\" \"xor $0xFF, %%rax\\n\" \"mov %%rax, %0\" : \"=r\"(x) : \"0\"(x));\nunion {{ char buf[BUF_SIZE]; long align; }} u;\nchar ****quad_ptr = malloc(sizeof(char ***) * 4);\nquad_ptr[0] = malloc(sizeof(char **));\n*quad_ptr[0] = malloc(sizeof(char *));\n**quad_ptr[0] = u.buf + {random.randint(1, buffer_size // 3)};\nint k = {random.randint(1, 10)}; OBFUSCATE(k); for (int l = 0; l < k; l++) {{ if (l % 2) {{ for (int i = 0; i < {random.randint(buffer_size + 20, buffer_size + 40)}; i++) {{ ***(*quad_ptr + (i ^ l) % k) = {random.randint(0, 255)}; }} }} }}\nfree(**quad_ptr[0]); free(*quad_ptr[0]); free(quad_ptr[0]); free(quad_ptr);\n"

    return f"// Ultra Buffer Overflow: {'Inline asm, unions, quad pointers' if obfuscation_level == 'hyper_extreme' else 'Self-modifying with triple pointers' if obfuscation_level == 'super_extreme' else 'Advanced structures'} (size={buffer_size})\n{base_code}"

def obfuscate_heap_overflow(obfuscation_level):
    var_name = generate_random_string(5)
    ptr_name = generate_random_string(5)
    alloc_size = random.randint(10, 30)
    base_code = f"char *{var_name} = malloc({alloc_size});\n"

    if obfuscation_level == "low":
        base_code += f"strcpy({var_name}, \"{generate_random_string(alloc_size + random.randint(10, 25))}\");\n"
    elif obfuscation_level == "medium":
        base_code += f"for (int i = 0; i < {alloc_size + random.randint(10, 20)}; i++) {{ {var_name}[i] = '{random.choice(string.ascii_letters)}'; }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *{ptr_name} = {var_name} + {random.randint(5, 10)};\nfor (int i = 0; i < {alloc_size + random.randint(15, 30)}; i++) {{ *({ptr_name} + i) = {random.randint(65, 90)}; }}\n"
    elif obfuscation_level == "very_high":
        base_code += f"char **{ptr_name} = malloc(sizeof(char *) * {alloc_size});\n{ptr_name}[0] = {var_name};\nfor (int i = 0; i < {alloc_size + random.randint(20, 40)}; i++) {{ *(*{ptr_name} + i) = {random.randint(65, 122)}; }}\nfree({ptr_name});\n"
    elif obfuscation_level == "extreme":
        base_code += f"struct {{ char *ptr; }} s = {{ {var_name} }};\nchar ***triple_ptr = malloc(sizeof(char **) * 2);\ntriple_ptr[0] = malloc(sizeof(char *));\n*triple_ptr[0] = s.ptr;\nfor (int i = 0; i < {alloc_size + random.randint(25, 50)}; i++) {{ **(*triple_ptr + i % 3) = {random.randint(32, 126)}; }}\nfree(*triple_ptr); free(triple_ptr);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define HEAP_OBF(x) ((x) << 2 | (x >> 3))\nchar **{ptr_name} = malloc(sizeof(char *) * {alloc_size});\n{ptr_name}[0] = {var_name};\nint k = HEAP_OBF({random.randint(1, 10)}); for (int i = 0; i < k + {alloc_size + random.randint(20, 50)}; i++) {{ *(*{ptr_name} + (i ^ k)) = {random.randint(32, 126)}; }}\nfree({ptr_name});\n"
    else:
        base_code += f"#define HEAP_MOD(x) asm volatile(\"mov %0, %%rax\\n\" \"shl $3, %%rax\\n\" \"mov %%rax, %0\" : \"=r\"(x) : \"0\"(x));\nunion {{ char *buf; long align; }} u = {{ {var_name} }};\nchar ****quad_ptr = malloc(sizeof(char ***) * 4);\nquad_ptr[0] = malloc(sizeof(char **));\n*quad_ptr[0] = malloc(sizeof(char *));\n**quad_ptr[0] = u.buf;\nint k = {random.randint(1, 10)}; HEAP_MOD(k); for (int i = 0; i < k + {alloc_size + random.randint(30, 60)}; i++) {{ if (i % 3) {{ ***(*quad_ptr + (i ^ k) % 5) = {random.randint(0, 255)}; }} }}\nfree(**quad_ptr[0]); free(*quad_ptr[0]); free(quad_ptr[0]); free(quad_ptr);\n"

    return f"// Ultra Heap Overflow: {'Inline asm, unions, quad pointers' if obfuscation_level == 'hyper_extreme' else 'Self-modifying pointers' if obfuscation_level == 'super_extreme' else 'Advanced structures'} (size={alloc_size})\n{base_code}free({var_name});\n"

def obfuscate_use_after_free(obfuscation_level):
    func_name = generate_random_string(6)
    ptr_name = generate_random_string(5)
    base_code = f"char *{ptr_name} = malloc(128);\n// Assume data in {ptr_name}\nfree({ptr_name});\n"

    if obfuscation_level == "low":
        base_code += f"printf(\"%s\", {ptr_name});\n"
    elif obfuscation_level == "medium":
        base_code += f"if (rand() % 3) {{ printf(\"%s\", {ptr_name}); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *copy = {ptr_name};\nprintf(\"%s\", copy);\n"
    elif obfuscation_level == "very_high":
        base_code += f"void *void_ptr = {ptr_name};\nprintf(\"%s\", (char *)void_ptr);\n"
    elif obfuscation_level == "extreme":
        base_code += f"union {{ char *str; int num; }} u;\nu.str = {ptr_name};\nfor (int i = 0; i < {random.randint(5, 15)}; i++) {{ u.num += i; }}\nif (u.num % 4 == 0) printf(\"%s\", u.str);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define UAF_OBF(x) ((x) ^ (x << 2))\nunion {{ char *str; int num; }} u = {{ .str = {ptr_name} }};\nint k = UAF_OBF({random.randint(1, 10)});\nif (k % 2) printf(\"%s\", u.str);\n"
    else:
        base_code += f"#define UAF_MOD(x) asm volatile(\"mov %0, %%rax\\n\" \"xor $0xAA, %%rax\\n\" \"mov %%rax, %0\" : \"=r\"(x) : \"0\"(x));\nstruct {{ char *ptr:64; }} s = {{ .ptr = {ptr_name} }};\nint k = {random.randint(1, 10)}; UAF_MOD(k);\nif ((k & 0xF) == 0) {{ asm volatile(\"mov %0, %%rdi\\n\" \"call printf\" :: \"s\"(s.ptr)); }}\n"

    return f"// Ultra Use-After-Free: {'Asm bitfield access' if obfuscation_level == 'hyper_extreme' else 'Union-based self-modifying' if obfuscation_level == 'super_extreme' else 'Union aliasing'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_double_free(obfuscation_level):
    func_name = generate_random_string(6)
    ptr_name = generate_random_string(5)
    base_code = f"char *{ptr_name} = malloc(128);\nfree({ptr_name});\n"

    if obfuscation_level == "low":
        base_code += f"free({ptr_name});\n"
    elif obfuscation_level == "medium":
        base_code += f"if (rand() % 2) {{ free({ptr_name}); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char **pp = &{ptr_name};\nfree(*pp);\n"
    elif obfuscation_level == "very_high":
        base_code += f"void *vp = {ptr_name};\nfree(vp);\n"
    elif obfuscation_level == "extreme":
        base_code += f"union {{ char *p; int i; }} u = {{ .p = {ptr_name} }};\nfree(u.p);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define FREE_OBF(x) free((void *)((long)x ^ 0xFF));\nFREE_OBF({ptr_name});\n"
    else:
        base_code += f"#define FREE_MOD(x) asm volatile(\"mov %0, %%rdi\\n\" \"call free\" :: \"r\"(x));\nunion {{ char *p; long l; }} u = {{ .p = {ptr_name} }};\nint k = {random.randint(1, 5)}; if (k & 1) {{ FREE_MOD(u.p); }}\n"

    return f"// Ultra Double-Free: {'Asm-based free' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated free' if obfuscation_level == 'super_extreme' else 'Union access'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_integer_overflow(obfuscation_level):
    func_name = generate_random_string(6)
    var1 = generate_random_string(4)
    var2 = generate_random_string(4)
    base_code = f"int {var1} = INT_MAX - {random.randint(1, 10)};\nint {var2} = {random.randint(10, 20)};\n"

    if obfuscation_level == "low":
        base_code += f"int result = {var1} + {var2};\n"
    elif obfuscation_level == "medium":
        base_code += f"if ({var1} > 0) {{ int result = {var1} + {var2}; }}\n"
    elif obfuscation_level == "high":
        base_code += f"int *p = &{var1};\nint result = *p + {var2};\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ int a; int b; }} u = {{ .a = {var1} }};\nint result = u.a + {var2};\n"
    elif obfuscation_level == "extreme":
        base_code += f"int result = 0;\nfor (int i = 0; i < {var2}; i++) {{ result = {var1} + i; }}\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define INT_OBF(x) ((x) << 3 | (x >> 2))\nint result = INT_OBF({var1}) + {var2};\n"
    else:
        base_code += f"#define INT_MOD(x, y) asm(\"mov %1, %%rax\\n\" \"add %%rbx, %%rax\\n\" \"mov %%rax, %0\" : \"=r\"(x) : \"0\"(x), \"b\"(y));\nint result = {var1};\nINT_MOD(result, {var2});\n"

    return f"// Ultra Integer Overflow: {'Asm-based arithmetic' if obfuscation_level == 'hyper_extreme' else 'Macro bit-shifting' if obfuscation_level == 'super_extreme' else 'Looped addition'} obfuscation\nvoid {func_name}() {{\n{base_code} // Use result\n}}\n"

def obfuscate_null_dereference(obfuscation_level):
    func_name = generate_random_string(6)
    ptr_name = generate_random_string(5)
    base_code = f"char *{ptr_name} = NULL;\n"

    if obfuscation_level == "low":
        base_code += f"*{ptr_name} = 'a';\n"
    elif obfuscation_level == "medium":
        base_code += f"if (!{ptr_name}) {{ *{ptr_name} = 'a'; }}\n"
    elif obfuscation_level == "high":
        base_code += f"char **pp = &{ptr_name};\n**pp = 'a';\n"
    elif obfuscation_level == "very_high":
        base_code += f"void *vp = {ptr_name};\n*((char *)vp) = 'a';\n"
    elif obfuscation_level == "extreme":
        base_code += f"union {{ char *p; int i; }} u = {{ .p = {ptr_name} }};\n*u.p = 'a';\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define NULL_OBF(x) ((x) ^ 0x1)\nchar *obf_ptr = (char *)NULL_OBF((long){ptr_name});\n*obf_ptr = 'a';\n"
    else:
        base_code += f"#define NULL_MOD(x) asm volatile(\"mov %0, %%rax\\n\" \"movb $'a', (%%rax)\" :: \"r\"(x));\nstruct {{ char *ptr:64; }} s = {{ .ptr = {ptr_name} }};\nNULL_MOD(s.ptr);\n"

    return f"// Ultra Null Dereference: {'Asm direct write' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated access' if obfuscation_level == 'super_extreme' else 'Union access'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_format_string(obfuscation_level):
    func_name = generate_random_string(6)
    input_var = generate_random_string(8)
    base_code = f"char {input_var}[128];\n// Assume input in {input_var}\n"

    if obfuscation_level == "low":
        base_code += f"printf({input_var});\n"
    elif obfuscation_level == "medium":
        base_code += f"if (strlen({input_var}) > 60) {{ printf({input_var}); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *fmt = malloc(128); strcpy(fmt, {input_var});\nprintf(fmt);\nfree(fmt);\n"
    elif obfuscation_level == "very_high":
        base_code += f"char *fmt = {input_var};\nfor (int i = 0; i < strlen(fmt); i++) {{ if (fmt[i] == '%') fmt[i+1] ^= 1; }}\nprintf(fmt);\n"
    elif obfuscation_level == "extreme":
        base_code += f"struct {{ char *str; }} s = {{ {input_var} }};\nchar **ptr = &s.str;\nint hash = 0; for (char *p = *ptr; *p; p++) hash += *p;\nif (hash % 2) printf(*ptr);\nelse {{ char buf[256]; sprintf(buf, *ptr); printf(buf); }}\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define FMT_OBF(f) ((char *)((long)f ^ 0x55))\nchar *obf_fmt = FMT_OBF({input_var});\nprintf(obf_fmt);\n"
    else:
        base_code += f"#define FMT_MOD(f) asm volatile(\"mov %0, %%rdi\\n\" \"call printf\" :: \"r\"(f));\nunion {{ char *fmt; long addr; }} u = {{ .fmt = {input_var} }};\nint k = {random.randint(1, 10)}; for (int i = 0; i < k; i++) {{ u.addr ^= i; }}\nif (k % 3) FMT_MOD(u.fmt);\n"

    return f"// Ultra Format String Exploit: {'Asm self-modifying' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated format' if obfuscation_level == 'super_extreme' else 'Hashed control flow'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_race_condition(obfuscation_level):
    func_name = generate_random_string(6)
    shared_var = generate_random_string(5)
    base_code = f"volatile int {shared_var} = 0;\n// Simulate threads\n"

    if obfuscation_level == "low":
        base_code += f"{shared_var}++;\n"
    elif obfuscation_level == "medium":
        base_code += f"if ({shared_var} == 0) {{ {shared_var}++; }}\n"
    elif obfuscation_level == "high":
        base_code += f"volatile int *p = &{shared_var};\n*p += 1;\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ int v; char c[4]; }} u = {{ .v = {shared_var} }};\nu.v++;\n"
    elif obfuscation_level == "extreme":
        base_code += f"int temp = {shared_var};\n{shared_var} = temp + 1;\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define RACE_OBF(x) ((x) + (x & 0xFF))\nvolatile int *p = &{shared_var};\n*p = RACE_OBF(*p);\n"
    else:
        base_code += f"#define RACE_MOD(x) asm volatile(\"lock add $1, (%0)\\n\" \"xor %0, %0\\n\" \"inc (%0)\" :: \"r\"(x));\nRACE_MOD(&{shared_var});\n"

    return f"// Ultra Race Condition Simulation: {'Asm non-locked increment' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated increment' if obfuscation_level == 'super_extreme' else 'Volatile pointer'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_deadlock(obfuscation_level):
    func_name = generate_random_string(6)
    lock1 = generate_random_string(5)
    lock2 = generate_random_string(5)
    base_code = f"int {lock1} = 0, {lock2} = 0;\n// Simulate mutex locks\n"

    if obfuscation_level == "low":
        base_code += f"while ({lock1}) {{ {lock2} = 1; }} // Deadlock\n"
    elif obfuscation_level == "medium":
        base_code += f"if ({lock1} == 0) {{ {lock1} = 1; while ({lock2}) {{ ; }} {lock2} = 1; }}\n"
    elif obfuscation_level == "high":
        base_code += f"volatile int *l1 = &{lock1}, *l2 = &{lock2};\nwhile (*l1) {{ *l2 = 1; }}\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ int l1; int l2; }} u = {{ .l1 = {lock1} }};\nwhile (u.l1) {{ u.l2 = 1; }}\n"
    elif obfuscation_level == "extreme":
        base_code += f"int *l1 = &{lock1};\nint temp = *l1;\nwhile (temp) {{ {lock2} = 1; temp = *l1; }}\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define LOCK_OBF(x) ((x) | (x << 1))\nvolatile int *l1 = &{lock1}, *l2 = &{lock2};\n*l1 = LOCK_OBF(*l1);\nwhile (*l1) {{ *l2 = 1; }}\n"
    else:
        base_code += f"#define LOCK_MOD(x, y) asm volatile(\"lock cmpxchg %1, (%0)\" :: \"r\"(&x), \"r\"(y));\nvolatile int *l1 = &{lock1}, *l2 = &{lock2};\nLOCK_MOD(*l1, 1);\nwhile (*l1) {{ LOCK_MOD(*l2, 1); }}\n"

    return f"// Ultra Deadlock Simulation: {'Asm-based locking' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated lock' if obfuscation_level == 'super_extreme' else 'Volatile lock'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_toctou(obfuscation_level):
    func_name = generate_random_string(6)
    file_var = generate_random_string(5)
    base_code = f"char *{file_var} = \"/tmp/file\";\n"

    if obfuscation_level == "low":
        base_code += f"if (access({file_var}, W_OK) == 0) {{ FILE *f = fopen({file_var}, \"w\"); }}\n"
    elif obfuscation_level == "medium":
        base_code += f"if (access({file_var}, W_OK) == 0) {{ sleep(1); FILE *f = fopen({file_var}, \"w\"); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *tmp = {file_var};\nif (access(tmp, W_OK) == 0) {{ FILE *f = fopen(tmp, \"w\"); }}\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ char *path; int i; }} u = {{ .path = {file_var} }};\nif (access(u.path, W_OK) == 0) {{ FILE *f = fopen(u.path, \"w\"); }}\n"
    elif obfuscation_level == "extreme":
        base_code += f"char *tmp = {file_var};\nint delay = {random.randint(1, 3)};\nif (access(tmp, W_OK) == 0) {{ while (delay--) {{ ; }} FILE *f = fopen(tmp, \"w\"); }}\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define TOCTOU_OBF(x) ((char *)((long)x ^ 0x33))\nchar *obf_path = TOCTOU_OBF({file_var});\nif (access(obf_path, W_OK) == 0) {{ FILE *f = fopen(obf_path, \"w\"); }}\n"
    else:
        base_code += f"#define TOCTOU_MOD(x) asm volatile(\"mov %0, %%rdi\\n\" \"call access\" :: \"r\"(x));\nunion {{ char *path; long addr; }} u = {{ .path = {file_var} }};\nint k = {random.randint(1, 5)}; u.addr ^= k;\nif (TOCTOU_MOD(u.path) == 0) {{ asm volatile(\"mov %0, %%rdi\\n\" \"call fopen\" :: \"r\"(u.path)); }}\n"

    return f"// Ultra TOCTOU: {'Asm-based file access' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated path' if obfuscation_level == 'super_extreme' else 'Delayed access'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_sql_injection(obfuscation_level):
    func_name = generate_random_string(6)
    payload = generate_random_string(15)
    separator = random.choice(["'", '"', "`"])
    table_name = generate_random_string(10)

    if obfuscation_level == "low":
        query = f"char *query = \"SELECT * FROM {table_name} WHERE id = {separator}{payload}{separator}\";\n"
    elif obfuscation_level == "medium":
        query = f"char *part1 = \"SELECT * FROM {table_name} WHERE id = {separator}\";\nchar *part2 = \"{payload}{separator}\";\nchar *query = strcat(part1, part2);\n"
    elif obfuscation_level == "high":
        query = f"char *query = malloc({random.randint(50, 200)});\nsprintf(query, \"SELECT * FROM {table_name} WHERE id = {separator}%s{separator}\", \"{payload}\" + {random.randint(1, 7)});\n"
    elif obfuscation_level == "very_high":
        encoded_payload = ''.join(chr(ord(c) + random.randint(1, 5)) for c in payload)
        shift = random.randint(1, 5)
        query = f"char *query = malloc({random.randint(100, 250)});\nchar *encoded = \"{encoded_payload}\";\nint shift = {shift}; for (int i = 0; i < strlen(encoded); i++) {{ encoded[i] -= shift; }}\nsprintf(query, \"SELECT * FROM {table_name} WHERE id = {separator}%s{separator}\", encoded);\n"
    elif obfuscation_level == "extreme":
        encoded_payload = ''.join(hex(ord(c))[2:] for c in payload)
        query = f"char *query = malloc({random.randint(200, 350)});\nchar *hex_encoded = \"{encoded_payload}\";\nchar decoded[{len(payload)}]; int idx = 0;\nfor (int i = 0; i < strlen(hex_encoded); i += 2) {{ char byte[3] = {{hex_encoded[i], hex_encoded[i+1], 0}}; decoded[idx++] = (char)strtol(byte, NULL, 16); }}\nsprintf(query, \"SELECT * FROM {table_name} WHERE id = {separator}%s{separator}\", decoded);\n"
    elif obfuscation_level == "super_extreme":
        encoded_payload = ''.join(bin(ord(c))[2:].zfill(8) for c in payload)
        query = f"#define DECODE_OBF(b) ((b-'0') << 7)\nchar *query = malloc({random.randint(200, 350)});\nchar *bin_encoded = \"{encoded_payload}\";\nchar decoded[{len(payload)}]; int idx = 0, byte = 0, bit = 0;\nfor (int i = 0; i < strlen(bin_encoded); i++) {{ byte = DECODE_OBF(bin_encoded[i]); if (++bit == 8) {{ decoded[idx++] = byte; byte = 0; bit = 0; }} }}\nsprintf(query, \"SELECT * FROM {table_name} WHERE id = {separator}%s{separator}\", decoded);\n"
    else:
        encoded_payload = ''.join(chr(ord(c) ^ random.randint(1, 255)) for c in payload)
        query = f"#define SQL_MOD(x, i) asm volatile(\"xor %%cl, %%al\\n\" \"mov %%al, %0\" : \"=r\"(x[i]) : \"0\"(x[i]), \"c\"({random.randint(1, 255)}));\nchar *query = malloc({random.randint(300, 400)});\nchar encoded[{len(payload)}] = \"{encoded_payload}\";\nfor (int i = 0; i < {len(payload)}; i++) {{ SQL_MOD(encoded, i); }}\nsprintf(query, \"SELECT * FROM {table_name} WHERE id = {separator}%s{separator}\", encoded);\n"

    return f"// Ultra SQL Injection: {'Asm XOR decoding' if obfuscation_level == 'hyper_extreme' else 'Binary macro decoding' if obfuscation_level == 'super_extreme' else 'Hex decoding'} with {separator} delimiter\nvoid {func_name}() {{\n{query}}}\n"

def obfuscate_command_injection(obfuscation_level):
    func_name = generate_random_string(6)
    cmd_var = generate_random_string(8)
    base_code = f"char {cmd_var}[128];\n// Assume user input in {cmd_var}\n"

    if obfuscation_level == "low":
        base_code += f"system({cmd_var});\n"
    elif obfuscation_level == "medium":
        base_code += f"if (strlen({cmd_var}) > 0) {{ system({cmd_var}); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *cmd = malloc(128); strcpy(cmd, {cmd_var});\nsystem(cmd);\nfree(cmd);\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ char *cmd; int i; }} u = {{ .cmd = {cmd_var} }};\nsystem(u.cmd);\n"
    elif obfuscation_level == "extreme":
        base_code += f"char *cmd = {cmd_var};\nint hash = 0; for (char *p = cmd; *p; p++) hash += *p;\nif (hash % 2) system(cmd);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define CMD_OBF(x) ((char *)((long)x ^ 0x77))\nchar *obf_cmd = CMD_OBF({cmd_var});\nsystem(obf_cmd);\n"
    else:
        base_code += f"#define CMD_MOD(x) asm volatile(\"mov %0, %%rdi\\n\" \"call system\" :: \"r\"(x));\nunion {{ char *cmd; long addr; }} u = {{ .cmd = {cmd_var} }};\nint k = {random.randint(1, 5)}; u.addr ^= k;\nif (k % 2) CMD_MOD(u.cmd);\n"

    return f"// Ultra Command Injection: {'Asm-based system call' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated command' if obfuscation_level == 'super_extreme' else 'Hashed control flow'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_path_traversal(obfuscation_level):
    func_name = generate_random_string(6)
    path_var = generate_random_string(8)
    base_code = f"char {path_var}[128];\n// Assume user input in {path_var}\n"

    if obfuscation_level == "low":
        base_code += f"FILE *f = fopen({path_var}, \"r\");\n"
    elif obfuscation_level == "medium":
        base_code += f"if (strlen({path_var}) > 0) {{ FILE *f = fopen({path_var}, \"r\"); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *path = malloc(128); strcpy(path, {path_var});\nFILE *f = fopen(path, \"r\");\nfree(path);\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ char *path; int i; }} u = {{ .path = {path_var} }};\nFILE *f = fopen(u.path, \"r\");\n"
    elif obfuscation_level == "extreme":
        base_code += f"char *path = {path_var};\nint hash = 0; for (char *p = path; *p; p++) hash += *p;\nif (hash % 2) {{ FILE *f = fopen(path, \"r\"); }}\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define PATH_OBF(x) ((char *)((long)x ^ 0x99))\nchar *obf_path = PATH_OBF({path_var});\nFILE *f = fopen(obf_path, \"r\");\n"
    else:
        base_code += f"#define PATH_MOD(x) asm volatile(\"mov %0, %%rdi\\n\" \"call fopen\" :: \"r\"(x));\nunion {{ char *path; long addr; }} u = {{ .path = {path_var} }};\nint k = {random.randint(1, 5)}; u.addr ^= k;\nif (k % 3) PATH_MOD(u.path);\n"

    return f"// Ultra Path Traversal: {'Asm-based file open' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated path' if obfuscation_level == 'super_extreme' else 'Hashed control flow'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_xml_entity_expansion(obfuscation_level):
    func_name = generate_random_string(6)
    xml_var = generate_random_string(8)
    base_code = f"char {xml_var}[256];\n// Assume XML input in {xml_var} with entities\n"

    if obfuscation_level == "low":
        base_code += f"xmlParseDoc({xml_var});\n"
    elif obfuscation_level == "medium":
        base_code += f"if (strlen({xml_var}) > 0) {{ xmlParseDoc({xml_var}); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *xml = malloc(256); strcpy(xml, {xml_var});\nxmlParseDoc(xml);\nfree(xml);\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ char *xml; int i; }} u = {{ .xml = {xml_var} }};\nxmlParseDoc(u.xml);\n"
    elif obfuscation_level == "extreme":
        base_code += f"char *xml = {xml_var};\nint hash = 0; for (char *p = xml; *p; p++) hash += *p;\nif (hash % 2) xmlParseDoc(xml);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define XML_OBF(x) ((char *)((long)x ^ 0xBB))\nchar *obf_xml = XML_OBF({xml_var});\nxmlParseDoc(obf_xml);\n"
    else:
        base_code += f"#define XML_MOD(x) asm volatile(\"mov %0, %%rdi\\n\" \"call xmlParseDoc\" :: \"r\"(x));\nunion {{ char *xml; long addr; }} u = {{ .xml = {xml_var} }};\nint k = {random.randint(1, 5)}; u.addr ^= k;\nif (k % 2) XML_MOD(u.xml);\n"

    return f"// Ultra XML Entity Expansion: {'Asm-based parsing' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated XML' if obfuscation_level == 'super_extreme' else 'Hashed control flow'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_denial_of_service(obfuscation_level):
    func_name = generate_random_string(6)
    resource_var = generate_random_string(5)
    base_code = f"int {resource_var} = 0;\n// Simulate resource exhaustion\n"

    if obfuscation_level == "low":
        base_code += f"while (1) {{ {resource_var}++; }}\n"
    elif obfuscation_level == "medium":
        base_code += f"if ({resource_var} == 0) {{ while (1) {{ {resource_var}++; }} }}\n"
    elif obfuscation_level == "high":
        base_code += f"volatile int *p = &{resource_var};\nwhile (1) {{ *p += 1; }}\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ int v; char c[4]; }} u = {{ .v = {resource_var} }};\nwhile (1) {{ u.v++; }}\n"
    elif obfuscation_level == "extreme":
        base_code += f"int temp = {resource_var};\nwhile (temp == {resource_var}) {{ {resource_var}++; }}\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define DOS_OBF(x) ((x) + (x & 0xFF))\nvolatile int *p = &{resource_var};\nwhile (DOS_OBF(*p) < INT_MAX) {{ *p += 1; }}\n"
    else:
        base_code += f"#define DOS_MOD(x) asm volatile(\"lock add $1, (%0)\\n\" \"jmp .+0\" :: \"r\"(x));\nvolatile int *p = &{resource_var};\nDOS_MOD(p);\n"

    return f"// Ultra Denial of Service Simulation: {'Asm infinite loop' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated loop' if obfuscation_level == 'super_extreme' else 'Infinite loop'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_uninitialized_memory_read(obfuscation_level):
    func_name = generate_random_string(6)
    var_name = generate_random_string(5)
    base_code = f"char {var_name}[128];\n// Uninitialized {var_name}\n"

    if obfuscation_level == "low":
        base_code += f"printf(\"%s\", {var_name});\n"
    elif obfuscation_level == "medium":
        base_code += f"if (rand() % 2) {{ printf(\"%s\", {var_name}); }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *p = {var_name};\nprintf(\"%s\", p);\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ char *buf; int i; }} u = {{ .buf = {var_name} }};\nprintf(\"%s\", u.buf);\n"
    elif obfuscation_level == "extreme":
        base_code += f"char *p = {var_name};\nint hash = 0; for (int i = 0; i < 128; i++) hash += p[i];\nif (hash % 2) printf(\"%s\", p);\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define UNINIT_OBF(x) ((char *)((long)x ^ 0xDD))\nchar *obf_buf = UNINIT_OBF({var_name});\nprintf(\"%s\", obf_buf);\n"
    else:
        base_code += f"#define UNINIT_MOD(x) asm volatile(\"mov %0, %%rdi\\n\" \"call printf\" :: \"r\"(x));\nunion {{ char *buf; long addr; }} u = {{ .buf = {var_name} }};\nint k = {random.randint(1, 5)}; u.addr ^= k;\nUNINIT_MOD(u.buf);\n"

    return f"// Ultra Uninitialized Memory Read: {'Asm-based read' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated buffer' if obfuscation_level == 'super_extreme' else 'Hashed control flow'} obfuscation\nvoid {func_name}() {{\n{base_code}}}\n"

def obfuscate_stack_leak(obfuscation_level):
    func_name = generate_random_string(6)
    stack_var = generate_random_string(5)
    base_code = f"char {stack_var}[128];\n// Sensitive data in {stack_var}\n"

    if obfuscation_level == "low":
        base_code += f"return {stack_var};\n"
    elif obfuscation_level == "medium":
        base_code += f"if (strlen({stack_var}) > 0) {{ return {stack_var}; }}\n"
    elif obfuscation_level == "high":
        base_code += f"char *p = {stack_var};\nreturn p;\n"
    elif obfuscation_level == "very_high":
        base_code += f"union {{ char *buf; int i; }} u = {{ .buf = {stack_var} }};\nreturn u.buf;\n"
    elif obfuscation_level == "extreme":
        base_code += f"char *p = {stack_var};\nint hash = 0; for (char *c = p; *c; c++) hash += *c;\nif (hash % 2) return p;\n"
    elif obfuscation_level == "super_extreme":
        base_code += f"#define STACK_OBF(x) ((char *)((long)x ^ 0xEE))\nchar *obf_buf = STACK_OBF({stack_var});\nreturn obf_buf;\n"
    else:
        base_code += f"#define STACK_MOD(x) asm volatile(\"mov %0, %%rax\\n\" \"ret\" :: \"r\"(x));\nunion {{ char *buf; long addr; }} u = {{ .buf = {stack_var} }};\nint k = {random.randint(1, 5)}; u.addr ^= k;\nSTACK_MOD(u.buf);\n"

    return f"// Ultra Stack Leak: {'Asm-based return' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated buffer' if obfuscation_level == 'super_extreme' else 'Hashed control flow'} obfuscation\nchar *{func_name}() {{\n{base_code}}}\n"

def obfuscate_privilege_escalation(obfuscation_level):
    func_name = generate_random_string(6)
    sys_call = random.choice(["setuid", "setgid", "execve", "setreuid"])
    param_value = random.randint(0, 150)

    if obfuscation_level == "low":
        code = f"{sys_call}({param_value});\n"
    elif obfuscation_level == "medium":
        code = f"int uid = {param_value};\nif (uid < {random.randint(500, 1500)}) {{ {sys_call}(uid); }}\n"
    elif obfuscation_level == "high":
        code = f"void *ptr = (void *){sys_call};\n((int (*)(int))ptr)({param_value + random.randint(1, 75)});\n"
    elif obfuscation_level == "very_high":
        code = f"void *ptr = (void *){sys_call};\nint dummy = {random.randint(100, 300)};\nfor (int i = 0; i < dummy % {random.randint(2, 15)}; i++) {{ dummy += i; }}\n((int (*)(int))ptr)({param_value} ^ dummy);\n"
    elif obfuscation_level == "extreme":
        code = f"typedef int (*sys_func)(int);\nsys_func ptr = (sys_func){sys_call};\nint obfuscated_param = {param_value};\nfor (int k = 0; k < {random.randint(3, 12)}; k++) {{ obfuscated_param = (obfuscated_param << 1) | (k % 2); }}\nswitch (obfuscated_param % 4) {{ case 0: ptr(obfuscated_param >> 1); break; case 1: ptr(obfuscated_param); break; default: ptr(0); }}\n"
    elif obfuscation_level == "super_extreme":
        code = f"#define PRIV_OBF(x) ((x) ^ (x << 3) | 0xAA)\ntypedef int (*sys_func)(int);\nsys_func ptr = (sys_func){sys_call};\nint param = PRIV_OBF({param_value});\nptr(param);\n"
    else:
        code = f"#define PRIV_MOD(p, v) asm volatile(\"mov %0, %%rdi\\n\" \"mov %1, %%rax\\n\" \"call *%%rax\" :: \"r\"(v), \"r\"(p));\nunion {{ void *fn; long addr; }} u = {{ .fn = (void *){sys_call} }};\nint k = {random.randint(1, 10)}; u.addr ^= k;\nif (k % 3) PRIV_MOD(u.fn, {param_value ^ random.randint(1, 255)});\n"

    return f"// Ultra Privilege Escalation: {'Asm-based call with unions' if obfuscation_level == 'hyper_extreme' else 'Macro-obfuscated call' if obfuscation_level == 'super_extreme' else 'Bit-shifted control flow'} obfuscation\nvoid {func_name}() {{\n{code}}}\n"

# -----------------------------
# Helper: parse returned string from the obfuscation functions
# Each obfuscation function returns a string where the first line is a comment like:
#   // Ultra Denial of Service Simulation: Macro-obfuscated loop obfuscation
# We split that into (vuln_title, obfuscation_label, code_body)
# -----------------------------
def parse_snippet_string(full_snippet: str):
    """
    Input: full_snippet string (typically starts with a comment line)
    Output: (vuln_title, obfuscation_label, code_body)
    """
    if not full_snippet:
        return ("", "", "")
    lines = full_snippet.splitlines()
    # find first non-empty line
    first_idx = 0
    while first_idx < len(lines) and lines[first_idx].strip() == "":
        first_idx += 1
    if first_idx >= len(lines):
        return ("", "", "")
    first_line = lines[first_idx].strip()
    code_body = "\n".join(lines[first_idx+1:]) if first_idx+1 < len(lines) else ""
    vuln_title = ""
    obf_label = ""
    # Expected comment starts with '//'
    if first_line.startswith("//"):
        comment = first_line.lstrip("/").strip()
        # try split on ':' to get title / obfuscation detail
        if ":" in comment:
            left, right = comment.split(":", 1)
            vuln_title = left.strip()
            obf_label = right.strip()
        else:
            vuln_title = comment
            obf_label = ""
    else:
        # no comment line: put the first line as title and rest as code
        vuln_title = first_line
        obf_label = ""
        # code_body already excludes first line, but we want full body in that case:
        if code_body == "":
            code_body = "\n".join(lines[first_idx+1:])
    return (vuln_title, obf_label, code_body)

# -----------------------------
# No-vulnerability (benign) snippet generator
# Produces harmless C snippets (printing, math, small utility functions)
# -----------------------------
NO_VULN_SNIPPETS_LIBRARY = [
    ("No Vulnerability - print_hello", "benign", "void print_hello() {\n    printf(\"Hello, world!\\n\");\n}\n"),
    ("No Vulnerability - add_func", "benign", "int add(int a, int b) {\n    return a + b;\n}\n"),
    ("No Vulnerability - factorial", "benign", "long factorial(int n) {\n    long r = 1;\n    for (int i = 2; i <= n; ++i) r *= i;\n    return r;\n}\n"),
    ("No Vulnerability - fibonacci", "benign", "int fib(int n) {\n    if (n < 2) return n;\n    int a = 0, b = 1;\n    for (int i = 2; i <= n; ++i) { int t = a + b; a = b; b = t; }\n    return b;\n}\n"),
    ("No Vulnerability - swap", "benign", "void swap_ints(int *a, int *b) {\n    int t = *a; *a = *b; *b = t;\n}\n"),
    ("No Vulnerability - bubble_sort", "benign", "void bubble_sort(int *arr, int n) {\n    for (int i = 0; i < n-1; ++i) for (int j = 0; j < n-i-1; ++j) if (arr[j] > arr[j+1]) { int t = arr[j]; arr[j] = arr[j+1]; arr[j+1] = t; }\n}\n")
]

def generate_no_vuln_snippet():
    title, label, code = random.choice(NO_VULN_SNIPPETS_LIBRARY)
    return {
        "vuln_type": "no_vulnerability",
        "vuln_title": title,
        "obfuscation_label": label,
        "code": code
    }

# -----------------------------
# Wrapper: calls the appropriate obfuscator and returns structured record
# -----------------------------
def generate_vuln_snippet_struct(vuln_type, obfuscation_level):
    """
    Calls the generator functions and parses the returned string into structured fields:
    returns dict with keys: vuln_type, vuln_title, obfuscation_label, code
    """
    full = "// Invalid vulnerability\n"
    if vuln_type == "buffer_overflow":
        full = obfuscate_buffer_overflow(obfuscation_level)
    elif vuln_type == "heap_overflow":
        full = obfuscate_heap_overflow(obfuscation_level)
    elif vuln_type == "use_after_free":
        full = obfuscate_use_after_free(obfuscation_level)
    elif vuln_type == "double_free":
        full = obfuscate_double_free(obfuscation_level)
    elif vuln_type == "integer_overflow":
        full = obfuscate_integer_overflow(obfuscation_level)
    elif vuln_type == "null_dereference":
        full = obfuscate_null_dereference(obfuscation_level)
    elif vuln_type == "format_string":
        full = obfuscate_format_string(obfuscation_level)
    elif vuln_type == "race_condition":
        full = obfuscate_race_condition(obfuscation_level)
    elif vuln_type == "deadlock":
        full = obfuscate_deadlock(obfuscation_level)
    elif vuln_type == "toctou":
        full = obfuscate_toctou(obfuscation_level)
    elif vuln_type == "sql_injection":
        full = obfuscate_sql_injection(obfuscation_level)
    elif vuln_type == "command_injection":
        full = obfuscate_command_injection(obfuscation_level)
    elif vuln_type == "path_traversal":
        full = obfuscate_path_traversal(obfuscation_level)
    elif vuln_type == "xml_entity_expansion":
        full = obfuscate_xml_entity_expansion(obfuscation_level)
    elif vuln_type == "denial_of_service":
        full = obfuscate_denial_of_service(obfuscation_level)
    elif vuln_type == "uninitialized_memory_read":
        full = obfuscate_uninitialized_memory_read(obfuscation_level)
    elif vuln_type == "stack_leak":
        full = obfuscate_stack_leak(obfuscation_level)
    elif vuln_type == "privilege_escalation":
        full = obfuscate_privilege_escalation(obfuscation_level)
    else:
        full = "// Invalid vulnerability type\n"

    vuln_title, obf_label, code_body = parse_snippet_string(full)
    # If code_body is empty, put the full string as code
    if code_body.strip() == "":
        code_body = full
    return {
        "vuln_type": vuln_type,
        "vuln_title": vuln_title,
        "obfuscation_label": obf_label,
        "code": code_body
    }

# -----------------------------
# Main snippet generator (mixes vuln + no_vuln if requested)
# - include_no_vuln: whether to include benign examples
# - no_vuln_fraction: fraction of examples that should be no_vulnerability (0..1)
# -----------------------------
def generate_code_snippets(num_snippets=DEFAULT_NUM_SNIPPETS, include_no_vuln=True, no_vuln_fraction=0.25):
    """
    Returns a list of tuples: (vuln_type, vuln_title, obfuscation_label, code)
    - num_snippets limited by MAX_SNIPPETS
    - include_no_vuln True will add benign snippets in the ratio no_vuln_fraction
    """
    if num_snippets > MAX_SNIPPETS:
        num_snippets = MAX_SNIPPETS
    snippets = []
    seen_codes = set()
    attempts = 0
    max_attempts = num_snippets * 8

    # number of no_vuln to include
    num_no_vuln = 0
    if include_no_vuln:
        num_no_vuln = int(round(num_snippets * float(no_vuln_fraction)))
        # ensure some space left for vuln snippets
        num_no_vuln = min(num_no_vuln, num_snippets - 1 if num_snippets > 1 else 0)

    while len(snippets) < num_snippets and attempts < max_attempts:
        # decide whether to produce a no_vuln snippet
        remaining = num_snippets - len(snippets)
        remaining_no_vuln_needed = num_no_vuln - sum(1 for s in snippets if s[0] == "no_vulnerability")
        produce_no_vuln = False
        if include_no_vuln and remaining_no_vuln_needed > 0:
            # probability biased to fill quota
            prob = remaining_no_vuln_needed / max(1, remaining)
            produce_no_vuln = random.random() < prob

        if produce_no_vuln:
            rec = generate_no_vuln_snippet()
            code = rec["code"]
            uniq_key = code.strip()
            if len(code) <= MAX_SNIPPET_LENGTH and uniq_key not in seen_codes:
                snippets.append((rec["vuln_type"], rec["vuln_title"], rec["obfuscation_label"], code))
                seen_codes.add(uniq_key)
        else:
            vuln_type = random.choice(VULN_TYPES)
            obfuscation_level = random.choice(OBFUSCATION_LEVELS)
            rec = generate_vuln_snippet_struct(vuln_type, obfuscation_level)
            code = rec["code"]
            uniq_key = code.strip()
            if len(code) <= MAX_SNIPPET_LENGTH and uniq_key not in seen_codes:
                snippets.append((rec["vuln_type"], rec["vuln_title"], rec["obfuscation_label"], code))
                seen_codes.add(uniq_key)
        attempts += 1

    return snippets

# -----------------------------
# CSV save and local storage
# -----------------------------
def save_to_csv(snippets, filename, keep_multiline_in_csv=True, datasets_dir=DATASETS_DIR):
    """
    Save snippets to CSV safely so internal commas/quotes/newlines do not break the table.

    Features:
    - encoding='utf-8-sig' for Excel compatibility (writes BOM)
    - csv.QUOTE_ALL and doublequote=True for broadest compatibility
    - optionally keep real multiline code in the 'code' field (recommended)
      (many tools like pandas.read_csv and Excel accept quoted multiline fields).
    - strips NULs which break CSV writers/readers.
    """
    safe_filename = sanitize_filename(filename)
    path = os.path.join(datasets_dir, safe_filename)
    os.makedirs(datasets_dir, exist_ok=True)

    # Open with utf-8-sig for better Excel compatibility (writes a BOM)
    with open(path, mode="w", newline="", encoding="utf-8-sig") as f:
        # Quote every field and use the standard double-quote escaping (""), which is widely supported.
        writer = csv.writer(f, quoting=csv.QUOTE_ALL, quotechar='"', doublequote=True)

        # New column order: snippet_id, class_label (vuln_type), vuln_title, obfuscation_label, code
        writer.writerow(["snippet_id", "class_label", "vuln_title", "obfuscation_label", "code"])
        for i, (vt, vt_title, ob, code) in enumerate(snippets, 1):
            # Normalize CRLF and remove NULs
            cleaned = code.replace("\r\n", "\n").replace("\x00", "")
            if keep_multiline_in_csv:
                # write code with actual newlines (CSV writer will quote the field)
                cleaned_code_field = cleaned
            else:
                # Replace actual newlines with the literal two-character sequence "\n"
                cleaned_code_field = cleaned.replace("\n", "\\n")
            writer.writerow([i, vt, vt_title, ob, cleaned_code_field])

    return path, safe_filename

# -----------------------------
# Local repo-inspection: find largest sequence number (snippets(<n>) pattern)
# -----------------------------
def get_next_snippet_index(datasets_dir=DATASETS_DIR) -> int:
    """
    Inspect local datasets folder for files with names starting with 'snippets(<n>)'
    Returns next index (max_n + 1).
    """
    pattern = re.compile(r"^snippets\((\d+)\)")
    max_n = 0
    try:
        for f in os.listdir(datasets_dir):
            base = os.path.basename(f)
            m = pattern.match(base)
            if m:
                n = int(m.group(1))
                if n > max_n:
                    max_n = n
        return max_n + 1
    except Exception:
        return 1

# -----------------------------
# Filename generation: include index and datetime
# -----------------------------
def build_output_filename(index: int) -> str:
    """
    Format: snippets(<index>)_<YYYYmmdd_HHMMSS>.csv
    Example: snippets(12)_20251125_153045.csv
    """
    ts = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return f"snippets({index})_{ts}.csv"

# -----------------------------
# Logging & state
# -----------------------------
current_index_lock = threading.Lock()
current_index = None

log_lock = threading.Lock()
logs = []
def log(msg: str):
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    entry = f"{ts} - {msg}"
    with log_lock:
        logs.append(entry)
        if len(logs) > 500:
            logs.pop(0)
    print(entry)

# -----------------------------
# Core generation/save logic (uses local datasets dir)
# -----------------------------
def perform_generation_and_save_with_index(idx: int, num_snippets: int = MAX_SNIPPETS, include_no_vuln=True, no_vuln_fraction=0.25):
    filename = build_output_filename(idx)
    log(f"Generate -> {filename} (count={num_snippets}) include_no_vuln={include_no_vuln} no_vuln_fraction={no_vuln_fraction}")
    try:
        snippets = generate_code_snippets(num_snippets, include_no_vuln=include_no_vuln, no_vuln_fraction=no_vuln_fraction)
    except Exception as e:
        msg = f"Generation failed: {e}"
        log(msg)
        return False, msg
    try:
        local_path, safe_filename = save_to_csv(snippets, filename, keep_multiline_in_csv=True)
    except Exception as e:
        msg = f"Failed to save CSV locally: {e}"
        log(msg)
        return False, msg

    msg = f"Saved locally at {local_path}"
    log(msg)
    return True, msg

# -----------------------------
# Actions used by Flask routes
# -----------------------------
def action_manual_generate_request(num_snippets):
    """
    Produces a new dataset file each time requested.
    It inspects the local datasets folder for the largest index, builds the filename as:
      snippets(<n>)_<YYYYmmdd_HHMMSS>.csv
    Then saves locally in DATASETS_DIR. Returns message.
    """
    global current_index
    try:
        n = int(num_snippets)
    except Exception:
        return "Error: number of snippets must be integer"
    if n <= 0:
        return "Error: number of snippets must be > 0"
    if n > MAX_SNIPPETS:
        n = MAX_SNIPPETS

    with current_index_lock:
        # always re-check local folder to find largest index at time of request
        next_idx = get_next_snippet_index(DATASETS_DIR)
        current_index = next_idx

    success, msg = perform_generation_and_save_with_index(current_index, num_snippets=n, include_no_vuln=True, no_vuln_fraction=0.25)
    if success:
        with current_index_lock:
            current_index += 1
    return msg

def action_run_once_now():
    global current_index
    with current_index_lock:
        if current_index is None:
            current_index = get_next_snippet_index(DATASETS_DIR)
        idx = current_index
    success, msg = perform_generation_and_save_with_index(idx, num_snippets=MAX_SNIPPETS, include_no_vuln=True, no_vuln_fraction=0.25)
    if success:
        with current_index_lock:
            current_index += 1
    return msg

def action_get_status():
    with current_index_lock:
        idx = current_index
    with log_lock:
        recent = "\n".join(logs[-50:])
    return f"Current index: {idx}\n\nRecent logs:\n{recent}"

# -----------------------------
# Flask UI (replaces Gradio)
# -----------------------------
app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET', 'dev_secret_change_me')

INDEX_HTML = """<!doctype html>
<html>
    <head>
        <meta charset="utf-8" />
        <title>Vulnerability Snippet Generator (Local)</title>
        <style>
            body {{ background: #111; color: #fff; font-family: 'Segoe UI', Arial, sans-serif; margin: 0; padding: 0; }}
            .container {{ max-width: 900px; margin: 2rem auto; padding: 2rem; background: #181818; border-radius: 12px; box-shadow: 0 2px 16px #0008; }}
            .card {{ background: #181818; border: 1px solid #333; padding: 1.5rem; border-radius: 10px; margin-bottom: 2rem; }}
            h1, h3 {{ color: #fff; }}
            label {{ display:block; margin-top:1rem; color: #eee; }}
            input[type=text], input[type=number] {{ width: 100%; padding:.5rem; background: #222; color: #fff; border: 1px solid #444; border-radius: 5px; }}
            button {{ background: #fff; color: #111; font-weight: bold; padding:.6rem 1.2rem; border-radius: 5px; border: none; margin-top:1rem; cursor: pointer; transition: background .2s, color .2s; }}
            button:hover {{ background: #222; color: #fff; border: 1px solid #fff; }}
            a {{ color: #8cf; text-decoration: underline; }}
            a:hover {{ color: #fff; }}
            pre {{ background:#222; color:#fff; border-radius:8px; padding:1rem; overflow:auto; }}
        </style>
    </head>
    <body>
        <div class="container">
        <h1>Vulnerability Snippet Generator — Local</h1>
        <div class="card">
            <h3>Manual generation</h3>
            <form method="post" action="/generate">
                <label>Number of snippets (max {max_snips})</label>
                <input type="number" name="num_snippets" value="{default_num}" min="1" max="{max_snips}" />
                <button type="submit">Generate and save dataset</button>
            </form>
            <form method="post" action="/run_now" style="margin-top:.5rem;">
                <button type="submit">Run once now (saves up to {max_snips} snippets)</button>
            </form>
            <p><a href="/datasets">Browse datasets folder</a></p>
        </div>
        <div class="card">
            <h3>Status / logs</h3>
            <pre>{{{{ logs }}}}</pre>
            <form method="get" action="/status">
                <button type="submit">Refresh status</button>
            </form>
        </div>
        </div>
    </body>
</html>
""".format(max_snips=MAX_SNIPPETS, default_num=DEFAULT_NUM_SNIPPETS)

@app.route('/', methods=['GET'])
def index():
    return render_template_string(INDEX_HTML, logs='\n'.join(logs[-50:]))

@app.route('/generate', methods=['POST'])
def generate():
    num = request.form.get('num_snippets') or request.form.get('num_snippets', DEFAULT_NUM_SNIPPETS)
    msg = action_manual_generate_request(num)
    flash(msg)
    return redirect(url_for('index'))

@app.route('/run_now', methods=['POST'])
def run_now():
    msg = action_run_once_now()
    flash(msg)
    return redirect(url_for('index'))

@app.route('/status', methods=['GET'])
def status():
    st = action_get_status()
    return render_template_string("<pre>{{status}}</pre><p><a href=\"/\">Back</a></p>", status=st)

@app.route('/datasets', methods=['GET'])
def list_datasets():
    files = sorted(os.listdir(DATASETS_DIR))
    lines = ['<ul>']
    for f in files:
        lines.append(f'<li><a href="/download/{f}">{f}</a></li>')
    lines.append('</ul>')
    return '<h2>Datasets folder</h2>' + '\n'.join(lines) + '<p><a href="/">Back</a></p>'

@app.route('/download/<path:filename>', methods=['GET'])
def download_file(filename):
    return send_from_directory(DATASETS_DIR, filename, as_attachment=True)

if __name__ == '__main__':
    try:
        with current_index_lock:
            current_index = get_next_snippet_index(DATASETS_DIR)
        log(f"Startup: determined next index = {current_index}")
    except Exception as e:
        with current_index_lock:
            current_index = 1
        log(f"Startup: failed to determine index, defaulting to 1: {e}")

    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)))
