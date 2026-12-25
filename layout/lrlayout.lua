-- Page layout support for the Liber Responsorialis.
--
-- 1. Markers: \gscore, \feast and \nocturn call lrlayout.mark(), which puts a
--    user_defined whatsit in the vertical list, so that every page knows which
--    pieces and titles it holds.
-- 2. Breaks: layout/<jobname>.breaks (written by layout/plan.py) lists the
--    markers before which a \newpage is inserted.
-- 3. Aeration: when a page is not full, its free space is distributed between
--    its lines of score, as long as their baselines are at most
--    lrlayout.maxpitch apart, around its scores and above its titles
--    (lrlayout.titleroom); the rest goes to the bottom of the page, and
--    nothing else (rubrics, titles) is stretched. An illustration that opens
--    a page is centred in the space between the top of the page and the next box.
-- 4. Page style: a level 1 or 2 feast whose title opens a page gets an empty
--    page style (no running head). Takes effect on the next compilation.
-- 5. Dump: every page's vertical list is written to <jobname>.lrdump, which
--    layout/plan.py (in measure mode) and layout/report.py read.
-- 6. Illustrations: layout/<jobname>.illus, also written by plan.py, lists the
--    markers before which an illustration goes (\lrillustration, or
--    \lrfullpage for a page of its own), and the chapters at whose end one goes.
--
-- Measure mode (\def\lrmeasure{} before loading): no breaks, no aeration,
-- and a giant \textheight so that each chapter flows on a single page, or on
-- several joined at pieces (J marker).

lrlayout = lrlayout or {}
local L = lrlayout
L.maxpitch = tex.sp('80pt')
L.staff = tex.sp('30pt') -- a line taller than this is a line of score
L.titleroom = tex.sp('1cm') -- aeration above a feast or nocturn title
L.measure = token.is_defined('lrmeasure')
L.userid = 0x4c52 -- 'LR'
L.joinat = tex.sp('12000pt') -- measure mode: break the giant page before the next piece

local GLUE, KERN, PENALTY = node.id('glue'), node.id('kern'), node.id('penalty')
local HLIST, VLIST, RULE, GLYPH = node.id('hlist'), node.id('vlist'), node.id('rule'), node.id('glyph')
local WHATSIT, USER = node.id('whatsit'), node.subtype('user_defined')
local MARK, INS = node.id('mark'), node.id('ins')

local function readlines(path)
  local t = {}
  local f = io.open(path, 'r')
  if f then
    for l in f:lines() do
      -- a comment line starts with #; elsewhere # marks an occurrence (see occkey)
      l = l:gsub('^%s+', ''):gsub('%s+$', '')
      if l ~= '' and l:sub(1, 1) ~= '#' then t[l] = true end
    end
    f:close()
  end
  return t
end

L.breaks = L.measure and {} or readlines('layout/' .. tex.jobname .. '.breaks')

-- illustrations: marker key (or X:<last marker of a chapter>), file, height in sp
-- or "page", width (full or half), planned page, and optionally "bottom": pushed
-- to the bottom of its page (only where the page ends, e.g. before a fixed block;
-- added by hand, plan.py does not write it)
local function readillus(path)
  local t = {}
  local f = io.open(path, 'r')
  if f then
    for l in f:lines() do
      local key, file, h, w = l:match('^([^#\t][^\t]*)\t([^\t]+)\t([^\t]+)\t([^\t]+)')
      if key then t[key] = {file = file, h = h, w = w, bottom = l:match('\tbottom%s*$') ~= nil} end
    end
    f:close()
  end
  return t
end
L.illus = L.measure and {} or readillus('layout/' .. tex.jobname .. '.illus')

local function illustration(key)
  local il = L.illus[key]
  if not il then return '' end
  local frac = il.w == 'half' and '0.5' or '1'
  if il.h == 'page' then
    return '\\lrfullpage{' .. il.file .. '}{' .. frac .. '}'
  end
  return (il.bottom and '\\par\\vskip 0pt plus 1filll ' or '') .. '\\lrillustration{' .. il.file .. '}{' .. il.h .. 'sp}{' .. frac .. '}'
end
L.toppages = readlines(tex.jobname .. '.lrtop')
L.newtop = {}
L.occ = {}

-- key of the n-th occurrence of a marker: 'S:A1N1R1', 'S:A1N1R1#2', ...
local function occkey(kind, id)
  local k = kind .. ':' .. id
  local n = (L.occ[k] or 0) + 1
  L.occ[k] = n
  if n > 1 then k = k .. '#' .. n end
  return k
end

function L.put(key)
  local n = node.new(WHATSIT, USER)
  n.user_id = L.userid
  n.type = 115 -- string
  n.value = key
  node.write(n)
end

-- kind: S (score start), E (score end), F (feast, id = code:level), N (nocturn, id = feast:number)
function L.mark(kind, id)
  local key = occkey(kind, id)
  if L.measure and kind == 'S' and tex.pagetotal > L.joinat then
    -- the giant page is filling up: break it here, before a piece, where
    -- nothing is discarded; the J marker tells the planner to join the pages
    L.pending = key
    tex.sprint('\\directlua{lrlayout.put("J")}\\penalty-10000 \\directlua{lrlayout.put(lrlayout.pending)}')
  elseif L.breaks[key] or L.illus[key] then
    -- the key goes through Lua, not through TeX, which would double its #
    L.pending = key
    tex.sprint((L.breaks[key] and '\\newpage' or '') .. illustration(key)
      .. '\\directlua{lrlayout.put(lrlayout.pending)}')
  else
    L.put(key)
  end
  L.lastkey = key
  L.chapterkeys = L.chapterkeys or {}
  table.insert(L.chapterkeys, key)
  if kind == 'N' then L.lastnocturn = key end
  if kind == 'F' and L.toppages[key] then
    tex.sprint('\\thispagestyle{empty}')
  end
end

-- at the end of a chapter: the illustration planned after its last marker
-- the key is the last marker of the chapter in the dump, which may miss a
-- marker that Lua saw last (a rubric inside a feast title): try the last
-- keys of the chapter, from the end
function L.chapterend()
  local keys = L.chapterkeys or {}
  for i = #keys, math.max(1, #keys - 4), -1 do
    if L.illus['X:' .. keys[i]] then
      tex.sprint(illustration('X:' .. keys[i]))
      break
    end
  end
  L.chapterkeys = {}
end

-- after a nocturn title: "Ut infra" if the title ends its page (U: lines of
-- the breaks file)
function L.afternocturn()
  if L.lastnocturn and L.breaks['U:' .. L.lastnocturn] then
    tex.sprint('\\utinfrarubric')
  end
end

-- text features of a score line: first text glyph is a versicle sign, and
-- presence of the repetenda sign
local textfont = {}
local function istext(fid)
  local v = textfont[fid]
  if v == nil then
    local f = font.getfont(fid)
    local name = f and (f.fullname or f.name or '') or ''
    v = not (name:find('gre') or name:find('Zallman'))
    textfont[fid] = v
  end
  return v
end

local function linefeatures(box)
  local first, dagger, versicle = nil, false, false
  local function walk(head)
    for n in node.traverse(head) do
      if n.id == GLYPH then
        if istext(n.font) then
          if first == nil then first = n.char end
          if n.char == 0x2020 then dagger = true end
          if n.char == 0x2123 then versicle = true end
        end
      elseif (n.id == HLIST or n.id == VLIST) and n.head then
        walk(n.head)
      end
    end
  end
  walk(box.head)
  local s = ''
  if first == 0x2123 then s = s .. 'V' end
  if versicle then s = s .. 'v' end
  if dagger then s = s .. 'D' end
  return s
end

local dump
local function dumpfile()
  if not dump then
    dump = io.open(tex.jobname .. '.lrdump', 'w')
    dump:write(string.format('VSIZE %d MAXDEPTH %d TOPSKIP %d CAP %d\n',
      tex.vsize, tex.maxdepth, tex.topskip.width, L.maxpitch))
  end
  return dump
end

-- an illustration box holds an I marker (\lrillustration)
local function isillus(box)
  for n in node.traverse_id(WHATSIT, box.head) do
    if n.subtype == USER and n.user_id == L.userid and n.value == 'I' then return true end
  end
  return false
end

local function writenode(f, n)
  local id = n.id
  if id == HLIST or id == VLIST then
    local feat = (id == HLIST) and linefeatures(n) or (isillus(n) and 'I' or '')
    f:write(string.format('B %d %d %s\n', n.height, n.depth, feat))
  elseif id == RULE then
    f:write(string.format('B %d %d\n', n.height, n.depth))
  elseif id == GLUE then
    f:write(string.format('G %d %d %d %d %d %d\n', n.width, n.stretch, n.stretch_order, n.shrink, n.shrink_order, n.subtype))
  elseif id == KERN then
    f:write(string.format('K %d\n', n.kern))
  elseif id == PENALTY then
    f:write(string.format('P %d\n', n.penalty))
  elseif id == WHATSIT and n.subtype == USER and n.user_id == L.userid then
    f:write('M ' .. n.value .. '\n')
  elseif id == WHATSIT or id == MARK or id == INS then
    -- \label, anchors, marks: not discarded at a break, and they make the
    -- following glue a legal breakpoint
    f:write('W\n')
  end
end

local function writepage(head, size)
  local f = dumpfile()
  f:write(string.format('PAGE %d %d\n', tex.count['c@page'], size))
  for n in node.traverse(head) do writenode(f, n) end
  if L.measure then
    -- the glues, kerns and penalties after the break, back on the
    -- contribution list, are discarded at the top of the next page: the
    -- planner needs them to join the giant pages (the break node itself
    -- comes first, its penalty set to 10000)
    f:write('REST\n')
    for n in node.traverse(tex.lists.contrib_head) do
      if n.id ~= GLUE and n.id ~= KERN and n.id ~= PENALTY then break end
      writenode(f, n)
    end
  end
  f:write(string.format('END %d\n', tex.outputpenalty))
  f:flush()
end

-- a level 1 or 2 feast marker before the first box of the page
local function feastattop(head)
  for n in node.traverse(head) do
    if n.id == HLIST or n.id == VLIST or n.id == RULE then return nil end
    if n.id == WHATSIT and n.subtype == USER and n.user_id == L.userid then
      local v = n.value
      if v:match('^F:') then
        local level = v:match('^F:[^:]*:(%d)')
        if level == '1' or level == '2' then return v end
      end
    end
  end
end

local function aerate(head, size)
  local box = node.vpack(node.copy_list(head))
  local excess = size - box.height - box.depth
  node.flush_list(box)
  if excess <= 0 then return end
  -- intervals that take the aeration: the last glue between two boxes, and
  -- its room: between two lines of score, below the maximal pitch; between
  -- a line of score and another box, or above a title, lrlayout.titleroom
  local gaps, prev, between, lastglue, title = {}, nil, 0, nil, false
  for n in node.traverse(head) do
    if n.id == HLIST or n.id == VLIST or n.id == RULE then
      if prev and lastglue then
        local staff = n.id == HLIST and n.height > L.staff
        local pstaff = prev.id == HLIST and prev.height > L.staff
        local room = 0
        if staff and pstaff then
          room = L.maxpitch - (prev.depth + between + n.height)
        elseif staff or pstaff or title then
          room = L.titleroom
        end
        if room > 0 then gaps[#gaps + 1] = {glue = lastglue, room = room} end
      end
      prev, between, lastglue, title = n, 0, nil, false
    elseif n.id == GLUE then
      between = between + n.width
      if n.stretch_order == 0 then lastglue = n end
    elseif n.id == KERN then
      between = between + n.kern
    elseif n.id == WHATSIT and n.subtype == USER and n.user_id == L.userid
        and n.value:match('^[FN]:') then
      title = true
    end
  end
  -- equal shares, each interval up to its room
  table.sort(gaps, function(a, b) return a.room < b.room end)
  local left = #gaps
  for _, g in ipairs(gaps) do
    local add = math.min(excess / left, g.room)
    g.glue.width = g.glue.width + add
    excess = excess - add
    left = left - 1
  end
  -- every other stretch is neutralised by a final fill
  for n in node.traverse_id(GLUE, head) do
    if n.stretch_order == 0 then n.stretch = 0 end
  end
  local fill = node.new(GLUE)
  fill.stretch, fill.stretch_order = 65536, 2
  node.insert_after(head, node.tail(head), fill)
end

-- an illustration that opens a page is centred in the space above the next box
local function centretop(head)
  local first
  for n in node.traverse(head) do
    if n.id == HLIST or n.id == VLIST or n.id == RULE then
      if first then
        local gap = 0
        for m in node.traverse(first.next) do
          if m == n then break end
          if m.id == GLUE then gap = gap + m.width elseif m.id == KERN then gap = gap + m.kern end
        end
        if gap <= 0 then return head end
        local down, up = node.new(KERN), node.new(KERN)
        down.kern, up.kern = gap // 2, -(gap // 2)
        head = node.insert_before(head, first, down)
        node.insert_after(head, first, up)
        return head
      end
      if n.id ~= VLIST or not isillus(n) then return head end
      first = n
    end
  end
  return head
end

-- multicols and paracol install their own output routine (multicols runs it
-- with \outputpenalty -10000 to take the partial page): only LaTeX's own
-- routine ships pages
local function incolumns()
  local out = tex.output or ''
  return not out:find('@makecol', 1, true)
end

local function preoutput(head, groupcode, size, packtype, maxdepth)
  -- below -10000, LaTeX's output routine does internal work (\clearpage,
  -- floats): not a page
  if not head or tex.outputpenalty < -10000 or incolumns() then return head end
  writepage(head, size)
  if not L.measure then
    local top = feastattop(head)
    if top then L.newtop[top] = true end
    aerate(head, size)
    head = centretop(head)
  end
  return head
end

luatexbase.add_to_callback('pre_output_filter', preoutput, 'lrlayout')

luatexbase.add_to_callback('stop_run', function()
  if dump then dump:close() end
  if not L.measure then
    local f = io.open(tex.jobname .. '.lrtop', 'w')
    local keys = {}
    for k in pairs(L.newtop) do keys[#keys + 1] = k end
    table.sort(keys)
    for _, k in ipairs(keys) do f:write(k .. '\n') end
    f:close()
  end
end, 'lrlayout')
