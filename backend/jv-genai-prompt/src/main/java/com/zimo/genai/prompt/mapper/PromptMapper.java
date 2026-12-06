package com.zimo.genai.prompt.mapper;

import com.zimo.genai.prompt.entity.PromptEntity;
import org.apache.ibatis.annotations.*;

import java.util.List;
import java.util.Map;

@Mapper
public interface PromptMapper {

    /** 通用筛选条件：关键字覆盖名称/标签/内容，status 为空时排除回收站（2） */
    String WHERE = "<where>"
            + "<if test='keyword != null and keyword != &quot;&quot;'> AND (name LIKE CONCAT('%',#{keyword},'%')"
            + " OR tags LIKE CONCAT('%',#{keyword},'%') OR content LIKE CONCAT('%',#{keyword},'%'))</if>"
            + "<if test='category != null and category != &quot;&quot;'> AND category = #{category}</if>"
            + "<if test='tag != null and tag != &quot;&quot;'> AND FIND_IN_SET(#{tag}, tags)</if>"
            + "<if test='status != null'> AND status = #{status}</if>"
            + "<if test='status == null'> AND status &lt;&gt; 2</if>"
            + "</where>";

    @Select("<script>SELECT * FROM tb_prompt_template " + WHERE
            + "<choose>"
            + "<when test='sort == \"updated\"'> ORDER BY updated_at DESC, id DESC</when>"
            + "<when test='sort == \"name\"'> ORDER BY name ASC</when>"
            + "<otherwise> ORDER BY id DESC</otherwise>"
            + "</choose> LIMIT #{offset}, #{size}</script>")
    List<PromptEntity> list(@Param("keyword") String keyword, @Param("category") String category,
                            @Param("tag") String tag, @Param("status") Integer status,
                            @Param("sort") String sort, @Param("offset") long offset, @Param("size") int size);

    @Select("<script>SELECT COUNT(*) FROM tb_prompt_template " + WHERE + "</script>")
    long count(@Param("keyword") String keyword, @Param("category") String category,
               @Param("tag") String tag, @Param("status") Integer status);

    @Select("SELECT * FROM tb_prompt_template WHERE id = #{id}")
    PromptEntity findById(@Param("id") Long id);

    @Select("<script>SELECT COUNT(*) FROM tb_prompt_template WHERE name = #{name} AND status &lt;&gt; 2"
            + "<if test='excludeId != null'> AND id &lt;&gt; #{excludeId}</if></script>")
    long countByName(@Param("name") String name, @Param("excludeId") Long excludeId);

    /** 上架模板按分类计数（广场分类角标） */
    @Select("<script>SELECT category, COUNT(*) AS cnt FROM tb_prompt_template WHERE status = 1"
            + "<if test='keyword != null and keyword != &quot;&quot;'> AND (name LIKE CONCAT('%',#{keyword},'%')"
            + " OR tags LIKE CONCAT('%',#{keyword},'%') OR content LIKE CONCAT('%',#{keyword},'%'))</if>"
            + " GROUP BY category</script>")
    List<Map<String, Object>> categoryStats(@Param("keyword") String keyword);

    /** 全部未删除模板的标签串，供筛选下拉聚合 */
    @Select("SELECT tags FROM tb_prompt_template WHERE status <> 2 AND tags IS NOT NULL AND tags <> ''")
    List<String> allTags();

    @Insert("INSERT INTO tb_prompt_template(name, content, variables, tags, category, status) "
            + "VALUES(#{name}, #{content}, #{variables}, #{tags}, #{category}, #{status})")
    @Options(useGeneratedKeys = true, keyProperty = "id")
    int insert(PromptEntity e);

    @Update("<script>UPDATE tb_prompt_template<set>"
            + "<if test='name != null'>name=#{name},</if>"
            + "<if test='content != null'>content=#{content},</if>"
            + "<if test='variables != null'>variables=#{variables},</if>"
            + "<if test='tags != null'>tags=#{tags},</if>"
            + "<if test='category != null'>category=#{category},</if>"
            + "<if test='status != null'>status=#{status},</if>"
            + "updated_at=NOW()"
            + "</set>WHERE id=#{id}</script>")
    int update(PromptEntity e);

    @Delete("DELETE FROM tb_prompt_template WHERE id=#{id}")
    int delete(@Param("id") Long id);
}
