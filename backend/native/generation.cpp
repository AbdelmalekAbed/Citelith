// CPU-only, framed evidence generation. Build against the pinned llama/ggml libraries.
#include "ggml-cpu.h"
#include "llama.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <csignal>
#include <dirent.h>
#include <fcntl.h>
#include <memory>
#include <sched.h>
#include <stdexcept>
#include <string>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <vector>

// Public libseccomp ABI. Linking the versioned library avoids a new system package.
extern "C" {
void *seccomp_init(uint32_t);
int seccomp_rule_add(void *, uint32_t, int, unsigned int, ...);
int seccomp_syscall_resolve_name(const char *);
int seccomp_attr_set(void *, unsigned int, uint32_t);
int seccomp_load(void *);
void seccomp_release(void *);
}

namespace {
constexpr uint32_t allow = 0x7fff0000;
constexpr uint32_t deny = 0x00050000 | EPERM;
constexpr int maximum_frame = 65536;
constexpr int context_size = 4096;
constexpr int input_limit = 3328;
constexpr int evidence_limit = 2000;
constexpr int output_limit = 384;
constexpr int batch_size = 512;
constexpr int thread_count = 4;

constexpr auto grammar = R"GBNF(
root ::= "{" ws "\"status\"" ws ":" ws ( answer | abstain ) ws "}"
select ::= "{" ws "\"status\"" ws ":" ws ( answer | abstain | partial ) ws "}"
answer ::= ( "\"answered\"" | "\"conflicting_evidence\"" ) claims
partial ::= "\"partial_evidence\"" claims
claims ::= ws "," ws "\"claims\"" ws ":" ws "[" ws claim ( ws "," ws claim )? ( ws "," ws claim )? ws "]"
abstain ::= "\"insufficient_evidence\"" ws "," ws "\"claims\"" ws ":" ws "[" ws "]"
claim ::= "{" ws "\"text\"" ws ":" ws string ws "," ws "\"evidence\"" ws ":" ws "[" ws reference ( ws "," ws reference )? ws "]" ws "}"
reference ::= "{" ws "\"evidence_id\"" ws ":" ws "\"E" [1-5] "\"" ws "," ws "\"quote\"" ws ":" ws string ws "}"
string ::= "\"" character+ "\""
character ::= [^"\\\x00-\x1f] | "\\" ( ["\\/bfnrt] | "u" [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] [0-9a-fA-F] )
ws ::= [ \t\r\n]{0,8}
)GBNF";

void require(bool condition) {
    if (!condition) {
        throw std::runtime_error("bounded generation failed");
    }
}

void restrict_syscalls(uint32_t policy, uint32_t entry, const std::vector<const char *> &names) {
    std::unique_ptr<void, decltype(&seccomp_release)> filter(seccomp_init(policy), seccomp_release);
    require(filter && seccomp_attr_set(filter.get(), 4, 1) == 0); // TSYNC
    for (const char *name : names) {
        auto number = seccomp_syscall_resolve_name(name);
        require(number >= 0 && seccomp_rule_add(filter.get(), entry, number, 0) == 0);
    }
    require(seccomp_load(filter.get()) == 0);
}

void limit(int resource, rlim_t value) {
    const rlimit limits{value, value};
    require(setrlimit(resource, &limits) == 0);
}

void bootstrap(pid_t parent) {
    require(prctl(PR_SET_PDEATHSIG, SIGKILL) == 0 && getppid() == parent);
    limit(RLIMIT_AS, 4ULL * 1024 * 1024 * 1024);
    limit(RLIMIT_CORE, 0);
    limit(RLIMIT_FSIZE, 0);
    limit(RLIMIT_CPU, 600);
    restrict_syscalls(allow, deny, {"socket", "socketpair", "io_uring_setup"});
}

void seal() {
    DIR *directory = opendir("/proc/self/fd");
    require(directory != nullptr);
    const int self = dirfd(directory);
    bool open = false;
    while (const auto *entry = readdir(directory)) {
        char *end = nullptr;
        const long descriptor = std::strtol(entry->d_name, &end, 10);
        open |= (*end == '\0' && descriptor > 2 && descriptor != self);
    }
    require(closedir(directory) == 0 && !open);
    limit(RLIMIT_NOFILE, 3);
    restrict_syscalls(deny, allow, {
        "read", "write", "close", "fstat", "lseek", "brk", "mmap", "munmap", "mremap",
        "mprotect", "madvise", "futex", "clock_gettime", "getrusage", "rt_sigaction",
        "rt_sigprocmask", "rt_sigreturn", "getpid", "gettid", "sched_yield", "sched_getaffinity",
        "sigaltstack", "exit", "exit_group",
    });

    // Harmless actual probes. No read, command, network connection or child is performed.
    require(syscall(SYS_openat, AT_FDCWD, "/etc/hosts", O_RDONLY, 0) == -1 && errno == EPERM);
    require(syscall(SYS_socket, AF_INET, SOCK_STREAM, 0) == -1 && errno == EPERM);
    require(syscall(SYS_clone, CLONE_THREAD, 0, 0, 0, 0) == -1 && errno == EPERM);
    require(syscall(SYS_execve, "/nonexistent-evidoc-probe", nullptr, nullptr) == -1 && errno == EPERM);
}

bool read_all(char *buffer, size_t length, bool empty_allowed = false) {
    size_t progress = 0;
    while (progress < length) {
        const ssize_t received = read(STDIN_FILENO, buffer + progress, length - progress);
        if (received == 0 && progress == 0 && empty_allowed) {
            return false;
        }
        require(received > 0);
        progress += received;
    }
    return true;
}

void write_all(const char *buffer, size_t length) {
    while (length > 0) {
        const ssize_t written = write(STDOUT_FILENO, buffer, length);
        require(written > 0);
        buffer += written;
        length -= written;
    }
}

void send(const std::string &body) {
    require(!body.empty() && body.size() <= maximum_frame);
    const uint32_t size = body.size();
    const std::array<char, 4> header = {
        char(size >> 24), char(size >> 16), char(size >> 8), char(size),
    };
    write_all(header.data(), header.size());
    write_all(body.data(), size);
}

std::string receive() {
    std::array<unsigned char, 4> header{};
    if (!read_all(reinterpret_cast<char *>(header.data()), header.size(), true)) {
        return {};
    }
    const unsigned size = (unsigned(header[0]) << 24) | (unsigned(header[1]) << 16)
                         | (unsigned(header[2]) << 8) | unsigned(header[3]);
    require(size > 0 && size <= maximum_frame);
    std::string result(size, '\0');
    read_all(result.data(), size);
    return result;
}

std::vector<llama_token> tokenize(const llama_vocab *vocab, const std::string &text, bool special) {
    std::vector<llama_token> tokens(text.size() + 8);
    const int count = llama_tokenize(vocab, text.data(), text.size(), tokens.data(), tokens.size(),
                                     false, special);
    require(count >= 0 && size_t(count) <= tokens.size());
    tokens.resize(count);
    return tokens;
}

using Time = std::chrono::steady_clock;

long millis(Time::time_point start) {
    return std::chrono::duration_cast<std::chrono::milliseconds>(Time::now() - start).count();
}

void decode(llama_context *context, llama_batch_ext *batch, const llama_token *tokens,
            llama_pos position, int count, bool output) {
    llama_batch_ext_clear(batch);
    for (int offset = 0; offset < count; ++offset) {
        const auto index = llama_batch_ext_add_token(batch, 0, tokens[offset]);
        const llama_pos current = position + offset;
        require(index >= 0 && llama_batch_ext_set_pos(batch, index, &current));
        require(llama_batch_ext_set_output_logits(batch, index, output && offset == count - 1));
    }
    require(llama_process(context, LLAMA_PROCESS_TYPE_DECODE, batch) == 0);
}

std::string generate(llama_context *context, const llama_vocab *vocab, const char *chat,
                     llama_batch_ext *batch, bool disable_thinking, const std::string &request) {
    // Trusted framed parent supplies exactly three NUL-delimited fields.
    const auto divider = request.find('\0', 1);
    require(divider != std::string::npos && divider > 1);
    const auto body = request.find('\0', divider + 1);
    require(body != std::string::npos && request.find('\0', body + 1) == std::string::npos);
    const std::string system = request.substr(1, divider - 1);
    const std::string user = request.substr(body + 1);
    const auto evidence = tokenize(vocab, request.substr(divider + 1, body - divider - 1), false);
    std::vector<char> rendered(maximum_frame);
    const llama_chat_message messages[] = {{"system", system.c_str()}, {"user", user.c_str()}};
    const int length = llama_chat_apply_template(chat, messages, 2, true, rendered.data(),
                                                  rendered.size());
    require(length > 0 && size_t(length) < rendered.size());
    std::string prompt(rendered.data(), length);
    // Pin the rendered role boundaries as well as the embedded template.
    require(prompt == "<|im_start|>system\n" + system + "<|im_end|>\n<|im_start|>user\n"
                      + user + "<|im_end|>\n<|im_start|>assistant\n");
    if (disable_thinking) {
        // Exact assistant suffix from the pinned Qwen3 template with enable_thinking=false.
        prompt += "<think>\n\n</think>\n\n";
    }
    auto tokens = tokenize(vocab, prompt, true);
    if (evidence.size() > evidence_limit || tokens.empty() || tokens.size() > input_limit
        || tokens.size() + output_limit > context_size) {
        return "error context_limit";
    }
    if (request[0] == 'T') {
        return "count " + std::to_string(tokens.size()) + " " + std::to_string(evidence.size());
    }
    require(request[0] == 'G' || request[0] == 'S');

    auto memory = llama_get_memory(context);
    llama_memory_clear(memory, true);
    const auto prefill = Time::now();
    for (size_t start = 0; start < tokens.size(); start += batch_size) {
        const int count = std::min(size_t(batch_size), tokens.size() - start);
        decode(context, batch, tokens.data() + start, start, count, start + count == tokens.size());
    }
    const long prefill_ms = millis(prefill);
    const auto generation = Time::now();
    std::unique_ptr<llama_sampler, decltype(&llama_sampler_free)> sampler(
        llama_sampler_chain_init(llama_sampler_chain_default_params()), llama_sampler_free);
    require(sampler != nullptr);
    auto *constraint = llama_sampler_init_grammar(vocab, grammar, request[0] == 'S' ? "select" : "root");
    require(constraint != nullptr);
    llama_sampler_chain_add(sampler.get(), constraint);
    llama_sampler_chain_add(sampler.get(), llama_sampler_init_greedy());

    std::string output;
    int produced = 0;
    for (; produced < output_limit; ++produced) {
        auto token = llama_sampler_sample(sampler.get(), context, -1);
        if (llama_vocab_is_eog(vocab, token)) {
            break;
        }
        std::array<char, 1024> piece{};
        const int count = llama_token_to_piece(vocab, token, piece.data(), piece.size(), 0, false);
        require(count >= 0);
        output.append(piece.data(), count);
        require(output.size() < 16384);
        decode(context, batch, &token, tokens.size() + produced, 1, true);
    }
    llama_memory_clear(memory, true);
    if (produced == output_limit) {
        return "error output_limit";
    }
    rusage usage{};
    require(getrusage(RUSAGE_SELF, &usage) == 0);
    return "ok " + std::to_string(tokens.size()) + " " + std::to_string(evidence.size()) + " "
        + std::to_string(produced) + " " + std::to_string(prefill_ms) + " "
        + std::to_string(millis(generation)) + " " + std::to_string(usage.ru_maxrss) + "\n" + output;
}
} // namespace

int main(int argc, char **argv) {
    try {
        require(argc == 3 || (argc == 4 && std::string(argv[3]) == "--no-repack"));
        const int fd = std::stoi(argv[1]);
        require(fd >= 3);
        bootstrap(std::stoi(argv[2]));
        llama_log_set([](ggml_log_level, const char *, void *) {}, nullptr);
        llama_backend_init();
        auto model_params = llama_model_default_params();
        model_params.n_gpu_layers = 0;
        if (argc == 4) {
            model_params.use_extra_bufts = false;
        }
        const std::string model_path = "/proc/self/fd/" + std::to_string(fd);
        auto *model = llama_model_load_from_file(model_path.c_str(), model_params);
        require(model && close(fd) == 0);
        const auto *vocab = llama_model_get_vocab(model);
        const auto *chat = llama_model_chat_template(model, nullptr);
        require(vocab && chat && *chat);
        std::array<char, 16> architecture{};
        require(llama_model_meta_val_str(model, "general.architecture", architecture.data(),
                                         architecture.size()) > 0);
        const std::string family(architecture.data());
        require(family == "qwen2" || family == "qwen3");
        // Qwen3-1.7B exposes a switch. Instruct-2507 uses the bare assistant opener.
        // The broker verifies the exact embedded template before sending any input.
        const bool disable_thinking = family == "qwen3" && std::strstr(chat, "enable_thinking");
        if (disable_thinking) {
            require(std::strstr(chat, "enable_thinking is false") != nullptr);
        }
        auto params = llama_context_default_params();
        params.n_ctx = context_size;
        params.n_batch = batch_size;
        params.n_ubatch = batch_size;
        params.n_threads = thread_count;
        params.n_threads_batch = thread_count;
        auto *context = llama_init_from_model(model, params);
        require(context != nullptr);
        auto *batch = llama_batch_ext_init(context);
        require(batch != nullptr);
        auto pool_params = ggml_threadpool_params_default(thread_count);
        auto *pool = ggml_threadpool_new(&pool_params);
        require(pool != nullptr);
        llama_attach_threadpool(context, pool, nullptr);
        auto warm = tokenize(vocab, "Warmup.", false);
        require(!warm.empty());
        decode(context, batch, warm.data(), 0, warm.size(), true);
        llama_memory_clear(llama_get_memory(context), true);
        seal();
        send(std::string("ready\n") + chat);

        while (true) {
            const std::string request = receive();
            if (request.empty()) {
                _exit(0);
            }
            send(generate(context, vocab, chat, batch, disable_thinking, request));
        }
    } catch (...) {
        _exit(70);
    }
}
