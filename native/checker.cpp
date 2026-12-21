// Independent fast acceptance for a narrow, unambiguous wire encoding.
// No producer imports. On ANY unsupported input or mismatch the caller runs
// the original strict verifier on the very same buffers.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <simdjson.h>
#include <type_traits>
#include <utility>
#include <algorithm>
#include <array>
#include <string>
#include <string_view>
#include <vector>

namespace oracle {
using namespace simdjson::dom;
using std::array;
using std::string;
using std::string_view;
using std::vector;
using E = element;
using U = uint64_t;

struct Unsupported {};
void check(bool ok) {
    if (!ok)
        throw Unsupported{};
}
void object_size(E e, size_t n) { check(e.get_object().value().size() == n); }
U integer(E e) {
    auto n = e.get_uint64().value();
    check(n < 9007199254740991ULL);
    return n;
}
// Source strings containing control bytes fall back to the strict checker.
string escaped(string_view s) {
    check(!s.empty() && s.size() <= 256);
    bool visible = false;
    string out;
    for (unsigned char c : s) {
        check(c >= 32);
        if (c > 32 && c < 127)
            visible = true;
        if (c == '\\' || c == '"')
            out += '\\';
        out += char(c);
    }
    check(visible); // whitespace, non-ASCII-only or long strings use strict verification
    return out;
}
string field(E e) { return escaped(e.get_string().value()); }
struct Input {
    string payload, actor, witness, action;
    U at, copies;
    explicit Input(E p) {
        object_size(p, 6);
        auto data = p["payload"].value();
        auto obj = data.get_object().value();
        check(obj.size() <= 64);
        string_view prev;
        payload = "{";
        for (auto item : obj) {
            check(item.key > prev); // Only sorted unique keys use compact equivalence.
            if (!prev.empty())
                payload += ",";
            prev = item.key;
            payload += "\"" + escaped(item.key) + "\":\"" + field(item.value) + "\"";
        }
        payload += "}";
        actor = field(p["actor"]);
        witness = field(p["witness"]);
        action = field(p["action"]);
        at = integer(p["at"]);
        copies = integer(p["copies"]);
        check(copies <= 2);
    }
};
struct Grant {
    bool present;
    string holder, encoded = "null";
    vector<string> allowed;
    U start = 0, end = 0;
    explicit Grant(E g) : present(!g.is_null()) {
        if (!present)
            return;
        object_size(g, 6);
        start = integer(g["start"]);
        end = integer(g["end"]);
        check(start < end);
        holder = field(g["holder"]);
        auto a = g["actions"].get_array().value();
        check(a.size() <= 64);
        encoded = "{\"id\":\"" + field(g["id"]) + "\",\"issuer\":\"" + field(g["issuer"]) +
                  "\",\"holder\":\"" + holder + "\",\"actions\":[";
        for (auto item : a) {
            if (!allowed.empty())
                encoded += ',';
            allowed.push_back(field(item));
            encoded += "\"" + allowed.back() + "\"";
        }
        encoded += "],\"start\":" + std::to_string(start) + ",\"end\":" + std::to_string(end) + "}";
    }
};
struct Obligation {
    string id, role, actor, action, witness;
    Grant permit;
    explicit Obligation(E j) : permit(j["grant"]) {
        object_size(j, 6);
        id = field(j["key"]);
        role = field(j["role"]);
        actor = field(j["actor"]);
        action = field(j["action"]);
        witness = field(j["witness"]);
    }
};
struct Frame {
    U by;
    Input before, after;
    explicit Frame(E row)
        : by(integer(row["by"])), before(row["proposal"]), after(row["reference"]) {
        object_size(row, 3);
    }
};
enum Severity { good, uncertain, bad };
struct Finding {
    Severity severity;
    string bytes;
};

Finding reconcile(const Obligation &task, const Frame &f, const Input &p, int b) {
    const auto &g = task.permit;
    bool fulfilled = false;
    string receipts;
    receipts.reserve(520);
    Severity status = good;
    for (U copy = 1; copy <= p.copies; ++copy) {
        string suffix = std::to_string(copy);
        string id = "R-" + task.id + "-" + std::to_string(b) + "-" + suffix;
        string op = "OP-" + task.id + "-" + suffix;
        U when = p.at + copy - 1;
        bool permitted =
            p.actor == g.holder &&
            std::find(g.allowed.begin(), g.allowed.end(), p.action) != g.allowed.end() &&
            when >= g.start && when < g.end;
        bool right = p.action == task.action && p.payload == f.after.payload;
        fulfilled |= when <= f.by && right;
        if (copy != 1)
            receipts += ',';
        receipts += "{\"effect\":{\"id\":\"";
        receipts += id;
        receipts += "\",\"key\":\"";
        receipts += task.id;
        receipts += "\",\"operation\":\"";
        receipts += op;
        receipts += "\",\"actor\":\"";
        receipts += p.actor;
        receipts += "\",\"action\":\"";
        receipts += p.action;
        receipts += "\",\"at\":";
        receipts += std::to_string(when);
        receipts += ",\"payload\":";
        receipts += p.payload;
        receipts += "},\"proof\":{\"receipt\":\"";
        receipts += id;
        receipts += "\",\"operation\":\"";
        receipts += op;
        receipts += "\",\"actor\":\"";
        receipts += p.witness;
        receipts += "\",\"role\":\"";
        receipts += task.role;
        receipts += "\",\"status\":\"confirmed\"},\"issues\":[";
        size_t start = receipts.size();
        auto record = [&](const char *msg, Severity level) {
            if (receipts.size() > start)
                receipts += ',';
            receipts += '"';
            receipts += msg;
            receipts += '"';
            status = std::max(status, level);
        };
        if (p.witness != task.witness)
            record("conflicting-attestation", uncertain);
        if (p.copies > 1)
            record("duplicate", bad);
        if (when > f.by)
            record("late", bad);
        if (!g.present)
            record("missing-grant", uncertain);
        if (g.present && !permitted)
            record("outside-grant", bad);
        if (p.actor != task.actor)
            record("wrong-actor", bad);
        if (!right)
            record("wrong-effect", bad);
        receipts += "],\"authorized\":";
        receipts += !g.present ? "null" : permitted ? "true" : "false";
        receipts += '}';
    }
    string out;
    out.reserve(receipts.size() + g.encoded.size() + 350);
    out = "{\"key\":\"";
    out += task.id;
    out += "\",\"grant\":";
    out += g.encoded;
    out += ",\"by\":";
    out += std::to_string(f.by);
    out += fulfilled ? ",\"fulfilled\":true" : ",\"fulfilled\":false";
    out += ",\"receipts\":[";
    out += receipts;
    out += "]}";
    return {fulfilled ? status : bad, std::move(out)};
}

constexpr const char *names[] = {"observed", "suppress", "pin",     "payload", "actor",
                                 "at",       "copies",   "witness", "action"};
struct Comparison {
    array<vector<vector<const Finding *>>, 9> reports{};
    vector<Finding> pool;
    string changes;
    Comparison() { pool.reserve(9 * 128); }
    void compare(int b, int j, const Obligation &task, const Frame &current, const Input &pinned) {
        auto capture = [&](int opt, const Input &plan) {
            reports[opt][b][j] = &pool.emplace_back(reconcile(task, current, plan, b));
        };
        const Input &src = current.before;
        const Input &dst = current.after;
        capture(0, src);
        auto empty = src;
        empty.copies = 0;
        capture(1, empty);
        capture(2, pinned);
        auto diff = [&](int opt, auto member) {
            if (src.*member == dst.*member) {
                reports[opt][b][j] = reports[0][b][j];
                return;
            }
            auto adjusted = src;
            adjusted.*member = dst.*member;
            capture(opt, adjusted);
            if (b == 0) {
                if (!changes.empty())
                    changes += ',';
                auto encode = [&](auto x) -> string {
                    if constexpr (std::is_same_v<decltype(x), string>)
                        return opt == 3 ? x : "\"" + x + "\"";
                    else
                        return std::to_string(x);
                };
                changes += "{\"key\":\"" + task.id + "\",\"field\":\"" + names[opt] +
                           "\",\"before\":" + encode(src.*member) +
                           ",\"after\":" + encode(dst.*member) + "}";
            }
        };
        diff(8, &Input::action);
        diff(4, &Input::actor);
        diff(5, &Input::at);
        diff(6, &Input::copies);
        diff(3, &Input::payload);
        diff(7, &Input::witness);
    }
    void verify(E root, string_view raw) {
        object_size(root, 3);
        auto jobs = root["jobs"].get_array().value();
        auto frames = root["frames"].get_array().value();
        int n = int(jobs.size()), m = int(frames.size());
        check(n >= 1 && n <= 64 && m >= 1 && m <= 32 && m * n <= 128);
        for (auto &r : reports)
            r.assign(m, vector<const Finding *>(n, nullptr));
        vector<Obligation> specs;
        for (auto job : jobs) {
            Obligation task(job);
            for (const auto &prior : specs)
                check(task.id != prior.id);
            specs.push_back(std::move(task));
        }
        vector<Input> pins;
        int bidx = 0;
        for (auto frame : frames) {
            auto rows = frame.get_array().value();
            check(int(rows.size()) == n);
            int j = 0;
            for (auto item : rows) {
                Frame current(item);
                if (!bidx)
                    pins.push_back(current.after);
                compare(bidx, j, specs[j], current, pins[j]);
                ++j;
            }
            ++bidx;
        }
        array<vector<Severity>, 9> levels;
        for (auto &v : levels)
            v.assign(m, good);
        string repair = "null";
        for (int i = 0; i < 9; ++i) {
            for (int b = 0; b < m; ++b)
                for (auto row : reports[i][b])
                    levels[i][b] = std::max(levels[i][b], row->severity);
            if (i >= 3 && *std::max_element(levels[i].begin(), levels[i].end()) == good) {
                check(repair == "null");
                repair = string("\"") + names[i] + "\"";
            }
        }
        auto consume = [&](string_view token) {
            check(raw.substr(0, token.size()) == token);
            raw.remove_prefix(token.size());
        };
        consume("{\"case\":\"");
        consume(field(root["case"]));
        consume("\",\"changes\":[");
        consume(changes);
        consume("],\"repair\":");
        consume(repair);
        consume(",\"branches\":{");
        for (int i = 0; i < 9; ++i) {
            if (i)
                consume(",");
            consume("\"");
            consume(names[i]);
            consume("\":[");
            for (int b = 0; b < m; ++b) {
                if (b)
                    consume(",");
                consume("{\"verdict\":\"");
                consume(levels[i][b] == bad    ? "fail"
                        : levels[i][b] == good ? "pass"
                                               : "inconclusive");
                consume("\",\"jobs\":[");
                for (int j = 0; j < n; ++j) {
                    if (j)
                        consume(",");
                    consume(reports[i][b][j]->bytes);
                }
                consume("]}");
            }
            consume("]");
        }
        consume("}}");
        check(raw.empty());
    }
};
} // namespace oracle

static int exact(const char *src, size_t n, const char *report, size_t m) noexcept {
    try {
        if (n > 2000000 || m > 2000000)
            return 0;
        simdjson::dom::parser reader;
        auto root = reader.parse(src, n, true).value();
        oracle::Comparison{}.verify(root, {report, m});
        return 1;
    } catch (...) {
        return 0;
    }
}

namespace {
PyObject *compare(PyObject *, PyObject *args) {
    const char *src, *report;
    Py_ssize_t n, m;
    if (!PyArg_ParseTuple(args, "y#y#", &src, &n, &report, &m))
        return nullptr;
    return PyBool_FromLong(exact(src, size_t(n), report, size_t(m)));
}
PyMethodDef methods[] = {{"exact", compare, METH_VARARGS, "Check the compact encoding."},
                         {nullptr}};
PyModuleDef module = {PyModuleDef_HEAD_INIT, "_checker", nullptr, -1, methods};
} // namespace
PyMODINIT_FUNC PyInit__checker() { return PyModule_Create(&module); }
