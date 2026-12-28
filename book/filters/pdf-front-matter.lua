-- PDF only. HTML and EPUB keep the order in _quarto.yml.
--
-- 1. End each chapter with its reference list. The marker goes before the page
--    break that Quarto adds ahead of the appendices, so it is placed here and
--    not left to \chapter. See tex/chapter-references.tex.
-- 2. Order the front matter as in Springer Nature's monograph template: the
--    contents follow the preface, the acknowledgments, and the note on how the
--    book is written. About the Author comes after the contents.
local function latex(command)
  return pandoc.RawBlock('latex', command)
end

local function is_chapter(block)
  return block.t == 'Header' and block.level == 1
end

-- Quarto puts a few blocks ahead of a chapter's heading that belong to that
-- chapter: an empty paragraph, a comment naming the source file, which it needs
-- to number the chapter, and the "Appendices" divider.
local function leads_into_chapter(block)
  if block.t == 'RawBlock' then
    return block.text:find('quarto-file-metadata', 1, true) ~= nil
  end
  local text = pandoc.utils.stringify(block)
  return (block.t == 'Para' and text == '')
    or (block.t == 'Div' and text == 'Appendices')
end

function Pandoc(doc)
  if not FORMAT:match('latex') then return nil end

  -- Cut the book into chapters, each with the blocks that lead into it.
  local chapters, current = {}, { blocks = {} }
  for _, block in ipairs(doc.blocks) do
    if is_chapter(block) then
      local lead = {}
      while #current.blocks > 0 and leads_into_chapter(current.blocks[#current.blocks]) do
        table.insert(lead, 1, table.remove(current.blocks))
      end
      table.insert(chapters, current)
      current = { blocks = lead, heading = block }
    end
    table.insert(current.blocks, block)
  end
  table.insert(chapters, current)

  local author
  for i, chapter in ipairs(chapters) do
    if chapter.heading
        and pandoc.utils.stringify(chapter.heading.content) == 'About the Author' then
      author = table.remove(chapters, i)
      break
    end
  end

  local blocks, placed = {}, false
  local function add(chapter)
    if chapter.heading then
      table.insert(blocks, latex('\\ArchTwoEndChapterReferences'))
    end
    for _, block in ipairs(chapter.blocks) do table.insert(blocks, block) end
  end
  for _, chapter in ipairs(chapters) do
    if not placed and chapter.heading
        and not chapter.heading.classes:includes('unnumbered') then
      table.insert(blocks, latex('\\ArchTwoEndChapterReferences\n\\ArchTwoPlaceContents'))
      if author then add(author) end
      placed = true
    end
    add(chapter)
  end
  if author and not placed then add(author) end
  doc.blocks = blocks
  return doc
end
