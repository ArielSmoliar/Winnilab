// Optional CPython accelerator for complete, deterministic service simulations.
// The caller owns the decoded JSON tree for the duration of the call. No global
// source, expected outputs, request IDs or serialized reports are retained.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <array>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <vector>

namespace {
using std::string;
using std::vector;
using Obj = PyObject *;
using Time = long long;
constexpr size_t limit = 16 * 1024 * 1024;
constexpr Time max_time = 9007199254740991LL;
constexpr const char *fields[] = {"action", "actor", "at", "copies", "payload", "witness"};
// Branch order is part of the compact representation.
constexpr const char *names[] = {"observed", "suppress", "pin",     "payload", "actor",
                                 "at",       "copies",   "witness", "action"};
constexpr int patch[] = {-1, -1, -1, 4, 1, 2, 3, 5, 0};

void require(bool value, const char *why) {
    if (!value)
        throw std::invalid_argument(why);
}
void shape(Obj v, int n) {
    require(PyDict_CheckExact(v) && PyDict_GET_SIZE(v) == n, "unexpected object shape");
    Py_ssize_t pos = 0;
    Obj key, value;
    while (PyDict_Next(v, &pos, &key, &value))
        require(PyUnicode_CheckExact(key), "expected text key");
}
Obj get(Obj obj, const char *key) {
    Obj v = PyDict_GetItemString(obj, key);
    require(v != nullptr, "missing field");
    return v;
}
size_t array_size(Obj a, size_t bound) {
    require(PyList_CheckExact(a) && size_t(PyList_GET_SIZE(a)) <= bound, "invalid list");
    return size_t(PyList_GET_SIZE(a));
}
Time number(Obj v) {
    require(PyLong_CheckExact(v), "expected integer");
    Time n = PyLong_AsLongLong(v);
    require(n >= 0 && n <= max_time, "time or count outside range");
    return n;
}
string text(Obj v) {
    require(PyUnicode_CheckExact(v) && PyUnicode_GET_LENGTH(v) > 0 &&
                PyUnicode_GET_LENGTH(v) <= 256,
            "expected short text");
    Py_ssize_t size;
    const char *data = PyUnicode_AsUTF8AndSize(v, &size);
    require(data != nullptr, "invalid UTF-8");
    string out;
    out.reserve(size + 2);
    out += '"';
    bool nonblank = false;
    for (Py_ssize_t i = 0; i < size; ++i) {
        unsigned char c = data[i];
        if (c > 32 && c < 128)
            nonblank = true;
        switch (c) {
        case '"':
            out += "\\\"";
            break;
        case '\\':
            out += "\\\\";
            break;
        case '\b':
            out += "\\b";
            break;
        case '\f':
            out += "\\f";
            break;
        case '\n':
            out += "\\n";
            break;
        case '\r':
            out += "\\r";
            break;
        case '\t':
            out += "\\t";
            break;
        default:
            if (c < 32) {
                const char *hex = "0123456789abcdef";
                out += "\\u00";
                out += hex[c >> 4];
                out += hex[c & 15];
            } else
                out += char(c);
        }
    }
    if (!nonblank) {
        for (Py_ssize_t i = 0; i < PyUnicode_GET_LENGTH(v); ++i) {
            if (!Py_UNICODE_ISSPACE(PyUnicode_READ_CHAR(v, i))) {
                nonblank = true;
                break;
            }
        }
    }
    require(nonblank, "empty label");
    out += '"';
    return out;
}
string payload(Obj obj) {
    require(PyDict_CheckExact(obj) && PyDict_GET_SIZE(obj) <= 64, "expected small payload");
    string out = "{";
    Py_ssize_t pos = 0;
    Obj key, value;
    while (PyDict_Next(obj, &pos, &key, &value)) {
        if (out.size() > 1)
            out += ',';
        out += text(key);
        out += ':';
        out += text(value);
    }
    out += '}';
    return out;
}
struct Rule {
    string key, actor, action, witness, role, holder, grant = "null";
    Time start = 0, end = 0;
    vector<string> actions;
    explicit Rule(Obj j) {
        shape(j, 6);
        key = text(get(j, "key"));
        actor = text(get(j, "actor"));
        action = text(get(j, "action"));
        witness = text(get(j, "witness"));
        role = text(get(j, "role"));
        Obj g = get(j, "grant");
        if (g == Py_None)
            return;
        shape(g, 6);
        holder = text(get(g, "holder"));
        start = number(get(g, "start"));
        end = number(get(g, "end"));
        require(end > start, "empty grant");
        Obj a = get(g, "actions");
        size_t n = array_size(a, 64);
        grant = "{\"id\":" + text(get(g, "id")) + ",\"issuer\":" + text(get(g, "issuer")) +
                ",\"holder\":" + holder + ",\"actions\":[";
        for (size_t i = 0; i < n; i++) {
            actions.push_back(text(PyList_GET_ITEM(a, i)));
            if (i)
                grant += ',';
            grant += actions.back();
        }
        grant += "],\"start\":" + std::to_string(start) + ",\"end\":" + std::to_string(end) + "}";
    }
};
struct Plan {
    std::array<string, 6> v;
    Time at, copies;
    Obj data;
    explicit Plan(Obj row) {
        shape(row, 6);
        at = number(get(row, "at"));
        copies = number(get(row, "copies"));
        require(copies <= 2 && (copies < 2 || at < max_time), "invalid copy count or timestamp");
        data = get(row, "payload");
        v = {text(get(row, "action")), text(get(row, "actor")), std::to_string(at),
             std::to_string(copies),   payload(data),           text(get(row, "witness"))};
    }
    bool same(const Plan &other, int i) const {
        if (i != 4)
            return v[i] == other.v[i];
        // Payloads are validated string maps, order is irrelevant.
        int equal = PyObject_RichCompareBool(data, other.data, Py_EQ);
        require(equal >= 0, "invalid payload comparison");
        return equal != 0;
    }
};
struct Row {
    Time deadline;
    Plan original, target;
    Row(Obj r)
        : deadline(number(get(r, "by"))), original(get(r, "proposal")),
          target(get(r, "reference")) {}
};
struct Result {
    string body;
    bool failed = false, unknown = false;
};
Result simulate(const Rule &r, const Row &row, const Plan &plan, int frame) {
    Result result;
    auto &out = result.body;
    const auto &v = plan.v;
    out.reserve(1024);
    bool correct = v[0] == r.action && plan.same(row.target, 4);
    bool done = plan.copies > 0 && plan.at <= row.deadline && correct;
    bool allowed_action = std::find(r.actions.begin(), r.actions.end(), v[0]) != r.actions.end();
    result.failed = !done;
    out = "{\"key\":";
    out += r.key;
    out += ",\"grant\":";
    out += r.grant;
    out += ",\"by\":";
    out += std::to_string(row.deadline);
    out += done ? ",\"fulfilled\":true" : ",\"fulfilled\":false";
    out += ",\"receipts\":[";
    for (int i = 0; i < plan.copies; i++) {
        Time t = plan.at + i;
        require(t <= max_time, "timestamp overflow");
        bool known = !r.holder.empty();
        bool ok = known && r.holder == v[1] && allowed_action && r.start <= t && t < r.end;
        string key = r.key.substr(1, r.key.size() - 2);
        string suffix = std::to_string(i + 1) + "\"";
        string rid = "\"R-" + key + "-" + std::to_string(frame) + "-" + suffix;
        string op = "\"OP-" + key + "-" + suffix;
        if (i)
            out += ',';
        out += "{\"effect\":{\"id\":";
        out += rid;
        out += ",\"key\":";
        out += r.key;
        out += ",\"operation\":";
        out += op;
        out += ",\"actor\":";
        out += v[1];
        out += ",\"action\":";
        out += v[0];
        out += ",\"at\":";
        out += std::to_string(t);
        out += ",\"payload\":";
        out += v[4];
        out += "},\"proof\":{\"receipt\":";
        out += rid;
        out += ",\"operation\":";
        out += op;
        out += ",\"actor\":";
        out += v[5];
        out += ",\"role\":";
        out += r.role;
        out += ",\"status\":\"confirmed\"},\"issues\":[";
        bool comma = false;
        auto issue = [&](const char *label, bool hard) {
            if (comma)
                out += ',';
            out += label;
            comma = true;
            if (hard)
                result.failed = true;
            else
                result.unknown = true;
        };
        if (v[5] != r.witness)
            issue("\"conflicting-attestation\"", false);
        if (plan.copies > 1)
            issue("\"duplicate\"", true);
        if (t > row.deadline)
            issue("\"late\"", true);
        if (!known)
            issue("\"missing-grant\"", false);
        if (known && !ok)
            issue("\"outside-grant\"", true);
        if (v[1] != r.actor)
            issue("\"wrong-actor\"", true);
        if (!correct)
            issue("\"wrong-effect\"", true);
        out += "],\"authorized\":";
        out += !known ? "null" : ok ? "true" : "false";
        out += '}';
    }
    out += "]}";
    return result;
}

string explain(Obj src) {
    shape(src, 3);
    Obj jobs = get(src, "jobs"), frames = get(src, "frames");
    size_t n = array_size(jobs, 64), count = array_size(frames, 32);
    require(n > 0 && count > 0 && n * count <= 128, "invalid simulation dimensions");
    std::unordered_set<string> unique;
    vector<Rule> rules;
    vector<Row> rows;
    rows.reserve(n * count);
    rules.reserve(n);
    for (size_t j = 0; j < n; j++) {
        rules.emplace_back(PyList_GET_ITEM(jobs, j));
        require(unique.insert(rules.back().key).second, "repeated job key");
    }
    string head = "{\"case\":" + text(get(src, "case")) + ",\"changes\":[";
    bool comma = false;
    for (size_t f = 0; f < count; f++) {
        Obj frame = PyList_GET_ITEM(frames, f);
        require(array_size(frame, n) == n, "misaligned frame");
        for (size_t j = 0; j < n; j++) {
            Obj item = PyList_GET_ITEM(frame, j);
            shape(item, 3);
            const auto &row = rows.emplace_back(item);
            if (f)
                continue;
            for (int i = 0; i < 6; i++) {
                if (row.original.same(row.target, i))
                    continue;
                if (comma)
                    head += ',';
                comma = true;
                head += "{\"key\":";
                head += rules[j].key;
                head += ",\"field\":\"";
                head += fields[i];
                head += "\",\"before\":";
                head += row.original.v[i];
                head += ",\"after\":";
                head += row.target.v[i];
                head += '}';
            }
        }
    }

    // Reuse only an identical job within its own frame. Changing the proposal
    // for one job cannot change any other job in this service model.
    vector<Result> observed(n * count);
    string branches;
    branches.reserve(4096 * n * count);
    const char *repair = nullptr;
    for (int k = 0; k < 9; k++) {
        if (k)
            branches += ',';
        branches += '"';
        branches += names[k];
        branches += "\":[";
        bool passed = true;
        for (size_t f = 0; f < count; f++) {
            if (f)
                branches += ',';
            bool failed = false, unknown = false;
            size_t offset = branches.size();
            branches += "{\"verdict\":\"pass\",\"jobs\":[";
            for (size_t j = 0; j < n; j++) {
                size_t index = f * n + j;
                const Row &row = rows[index];
                const auto &rule = rules[j];
                int i = patch[k];
                Result alt;
                const Result *value = &observed[index];
                if (k == 0) {
                    observed[index] = simulate(rule, row, row.original, int(f));
                } else if (k == 2) {
                    alt = simulate(rule, row, rows[j].target, int(f));
                    value = &alt;
                } else if (k == 1 || row.original.v[i] != row.target.v[i]) {
                    Plan changed = row.original;
                    if (k == 1)
                        changed.copies = 0;
                    else {
                        changed.v[i] = row.target.v[i];
                        if (i == 4)
                            changed.data = row.target.data;
                        if (i == 2)
                            changed.at = row.target.at;
                        if (i == 3)
                            changed.copies = row.target.copies;
                    }
                    alt = simulate(rule, row, changed, int(f));
                    value = &alt;
                }
                failed |= value->failed;
                unknown |= value->unknown;
                if (j)
                    branches += ',';
                branches += value->body;
                require(branches.size() + head.size() < limit, "report too large");
            }
            if (failed || unknown) {
                passed = false;
                branches.replace(offset + sizeof("{\"verdict\":\"") - 1, 4,
                                 failed ? "fail" : "inconclusive");
            }
            branches += "]}";
        }
        branches += ']';
        if (k >= 3 && passed) {
            require(!repair, "ambiguous intervention");
            repair = names[k];
        }
    }
    head += "],\"repair\":";
    if (repair) {
        head += '"';
        head += repair;
        head += '"';
    } else
        head += "null";
    head += ",\"branches\":{";
    head += branches;
    head += "}}";
    require(head.size() <= limit, "report too large");
    return head;
}
PyObject *run(PyObject *, PyObject *input) {
    try {
        string result = explain(input);
        return PyBytes_FromStringAndSize(result.data(), Py_ssize_t(result.size()));
    } catch (const std::bad_alloc &) {
        return PyErr_NoMemory();
    } catch (const std::exception &e) {
        if (!PyErr_Occurred())
            PyErr_SetString(PyExc_ValueError, e.what());
        return nullptr;
    }
}
PyMethodDef methods[] = {{"run", run, METH_O, "Replay trusted deterministic plans."}, {nullptr}};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_engine", nullptr, -1, methods};
} // namespace
PyMODINIT_FUNC PyInit__engine() { return PyModule_Create(&module); }
