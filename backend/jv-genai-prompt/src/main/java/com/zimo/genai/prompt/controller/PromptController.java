package com.zimo.genai.prompt.controller;

import com.zimo.genai.comm.api.Result;
import com.zimo.genai.comm.auth.RequireRole;
import com.zimo.genai.prompt.entity.PromptEntity;
import com.zimo.genai.prompt.mapper.PromptMapper;
import org.springframework.web.bind.annotation.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** 提示词管理：模板 CRUD、分类统计、回收站 */
@RestController
@RequestMapping("/api/prompts")
public class PromptController {

    /** 变量占位符：{{ var }} */
    private static final Pattern VAR_PATTERN = Pattern.compile("\\{\\{\\s*([\\w\\u4e00-\\u9fa5.-]+)\\s*\\}\\}");

    /** 合法分类（与前端分类页签保持一致） */
    private static final Set<String> CATEGORIES = Set.of(
            "通用", "编程开发", "办公效能", "RAG 问答", "翻译", "教育培训",
            "医疗健康", "法律", "金融", "市场营销", "电商", "新媒体",
            "人力资源", "客服", "数据分析", "产品", "IT 运维", "学术科研", "生活服务",
            "项目管理", "知识付费", "爆款文案", "爆款短视频", "爆款小说", "爆款短剧剧本",
            "图片海报生成", "提示词工具", "其他");

    private final PromptMapper mapper;

    public PromptController(PromptMapper mapper) { this.mapper = mapper; }

    @GetMapping
    public Result<Map<String, Object>> list(@RequestParam(required = false) String keyword,
                                            @RequestParam(required = false) String category,
                                            @RequestParam(required = false) String tag,
                                            @RequestParam(required = false) Integer status,
                                            @RequestParam(defaultValue = "id") String sort,
                                            @RequestParam(defaultValue = "1") long page,
                                            @RequestParam(defaultValue = "20") long size) {
        long p = Math.max(1, page);
        long s = Math.min(200, Math.max(1, size));
        String kw = trimToNull(keyword);
        String cat = trimToNull(category);
        String tg = trimToNull(tag);
        Map<String, Object> data = new HashMap<>();
        data.put("total", mapper.count(kw, cat, tg, status));
        data.put("page", p);
        data.put("size", s);
        data.put("list", mapper.list(kw, cat, tg, status, sort, (p - 1) * s, (int) s));
        return Result.ok(data);
    }

    /** 广场分类角标：仅统计已上架模板，支持关键字联动 */
    @GetMapping("/stats")
    public Result<Map<String, Object>> stats(@RequestParam(required = false) String keyword) {
        Map<String, Long> byCategory = new LinkedHashMap<>();
        long total = 0L;
        for (Map<String, Object> row : mapper.categoryStats(trimToNull(keyword))) {
            Object cat = row.get("category");
            Object cnt = row.get("cnt");
            String key = cat == null || String.valueOf(cat).isBlank() ? "其他" : String.valueOf(cat);
            long n = cnt instanceof Number ? ((Number) cnt).longValue() : 0L;
            byCategory.merge(key, n, Long::sum);
            total += n;
        }
        Map<String, Object> data = new HashMap<>();
        data.put("total", total);
        data.put("byCategory", byCategory);
        return Result.ok(data);
    }

    /** 全部标签（去重排序），供管理页筛选下拉 */
    @GetMapping("/tags")
    public Result<List<String>> tags() {
        Set<String> set = new TreeSet<>();
        for (String raw : mapper.allTags()) {
            for (String t : splitTags(raw)) set.add(t);
        }
        return Result.ok(new ArrayList<>(set));
    }

    @GetMapping("/{id}")
    public Result<Object> detail(@PathVariable Long id) {
        PromptEntity e = mapper.findById(id);
        if (e == null) return Result.fail(404, "模板不存在");
        return Result.ok(e);
    }

    @RequireRole("ADMIN")
    @PostMapping
    public Result<Object> create(@RequestBody PromptEntity e) {
        String name = trimToNull(e.getName());
        String content = trimToNull(e.getContent());
        if (name == null) return Result.fail(400, "模板名称不能为空");
        if (name.length() > 128) return Result.fail(400, "模板名称不能超过 128 个字符");
        if (content == null) return Result.fail(400, "模板内容不能为空");
        if (mapper.countByName(name, null) > 0) return Result.fail(409, "已存在同名模板「" + name + "」");

        e.setName(name);
        e.setContent(content);
        e.setVariables(deriveVars(content));
        e.setTags(normalizeTags(e.getTags()));
        e.setCategory(normalizeCategory(e.getCategory()));
        if (e.getStatus() == null || (e.getStatus() != 0 && e.getStatus() != 1)) e.setStatus(1);
        mapper.insert(e);
        return Result.ok(mapper.findById(e.getId()));
    }

    @RequireRole("ADMIN")
    @PutMapping("/{id}")
    public Result<Object> update(@PathVariable Long id, @RequestBody PromptEntity e) {
        PromptEntity exist = mapper.findById(id);
        if (exist == null) return Result.fail(404, "模板不存在");

        if (e.getName() != null) {
            String name = trimToNull(e.getName());
            if (name == null) return Result.fail(400, "模板名称不能为空");
            if (name.length() > 128) return Result.fail(400, "模板名称不能超过 128 个字符");
            if (mapper.countByName(name, id) > 0) return Result.fail(409, "已存在同名模板「" + name + "」");
            e.setName(name);
        }
        if (e.getContent() != null) {
            String content = trimToNull(e.getContent());
            if (content == null) return Result.fail(400, "模板内容不能为空");
            e.setContent(content);
            e.setVariables(deriveVars(content));
        }
        if (e.getTags() != null) e.setTags(normalizeTags(e.getTags()));
        if (e.getCategory() != null) e.setCategory(normalizeCategory(e.getCategory()));
        if (e.getStatus() != null && e.getStatus() != 0 && e.getStatus() != 1 && e.getStatus() != 2) {
            return Result.fail(400, "状态值不合法");
        }
        e.setId(id);
        mapper.update(e);
        return Result.ok(mapper.findById(id));
    }

    /** 默认软删除（进回收站）；hard=true 时彻底删除 */
    @RequireRole("ADMIN")
    @DeleteMapping("/{id}")
    public Result<Object> delete(@PathVariable Long id,
                                 @RequestParam(defaultValue = "false") boolean hard) {
        if (hard) {
            mapper.delete(id);
        } else {
            PromptEntity e = new PromptEntity();
            e.setId(id);
            e.setStatus(2);
            mapper.update(e);
        }
        return Result.ok(Map.of("id", id));
    }

    /* ---------- 内部工具 ---------- */

    private static String trimToNull(String v) {
        if (v == null) return null;
        String t = v.trim();
        return t.isEmpty() ? null : t;
    }

    private static List<String> splitTags(String raw) {
        List<String> out = new ArrayList<>();
        if (raw == null) return out;
        for (String s : raw.split("[,，]")) {
            String t = s.trim();
            if (!t.isEmpty()) out.add(t);
        }
        return out;
    }

    private static String normalizeTags(String raw) {
        return String.join(",", new LinkedHashSet<>(splitTags(raw)));
    }

    private static String normalizeCategory(String raw) {
        String c = trimToNull(raw);
        return c != null && CATEGORIES.contains(c) ? c : "其他";
    }

    /** 由内容提取 {{变量}}，去重保序 */
    private static String deriveVars(String content) {
        Set<String> vars = new LinkedHashSet<>();
        Matcher m = VAR_PATTERN.matcher(content == null ? "" : content);
        while (m.find()) vars.add(m.group(1));
        return String.join(",", vars);
    }
}
