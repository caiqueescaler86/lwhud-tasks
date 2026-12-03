"""DS Intel UI strings; player names and machine-readable identifiers stay unchanged."""
LANGS = ("pt", "en", "tr", "zh")
LABELS = {
  "module": [
    "Módulo",
    "Module",
    "Modül",
    "模块"
  ],
  "alliance_module": [
    "Inteligência da aliança",
    "Alliance Intel",
    "İttifak istihbaratı",
    "联盟情报"
  ],
  "ds_module": [
    "DS Intel · Desert Storm",
    "DS Intel · Desert Storm",
    "DS Intel · Çöl Fırtınası",
    "DS Intel · 沙漠风暴"
  ],
  "login": [
    "Entre primeiro no portal da aliança.",
    "Sign in to the alliance portal first.",
    "Önce ittifak portalında oturum açın.",
    "请先登录联盟门户。"
  ],
  "signout": [
    "Sair",
    "Sign out",
    "Çıkış yap",
    "退出登录"
  ],
  "retry": [
    "Tentar novamente (respeita o cache)",
    "Retry connection (cache limits apply)",
    "Yeniden dene (önbellek sınırları geçerli)",
    "重试连接（受缓存限制）"
  ],
  "refresh": [
    "Consultar novamente (respeita o cache)",
    "Check again (cache limits apply)",
    "Tekrar kontrol et (önbellek sınırları geçerli)",
    "再次查询（受缓存限制）"
  ],
  "refresh_status": [
    "Última consulta bem-sucedida: {checked} · Cache: {seconds}s · Leituras hoje (UTC): {attempts}/{limit}",
    "Last successful query: {checked} · Cache: {seconds}s · Reads today (UTC): {attempts}/{limit}",
    "Son başarılı sorgu: {checked} · Önbellek: {seconds} sn · Bugünkü okumalar (UTC): {attempts}/{limit}",
    "最近成功查询：{checked} · 缓存：{seconds}秒 · 今日读取次数（UTC）：{attempts}/{limit}"
  ],
  "empty_stale": [
    "A última consulta bem-sucedida estava vazia. Não foi possível confirmar se chegaram novos confrontos.",
    "The last successful query was empty. New matches could not be verified.",
    "Son başarılı sorgu boştu. Yeni maçlar doğrulanamadı.",
    "上次成功查询无数据，暂时无法确认是否有新对阵。"
  ],
  "cache": [
    "Dados da semana · cache compartilhado de 5 min · sem Groq",
    "Weekly data · shared 5-minute cache · no Groq",
    "Haftalık veriler · paylaşılan 5 dk önbellek · Groq yok",
    "本周数据 · 共享5分钟缓存 · 不使用Groq"
  ],
  "stale": [
    "Exibindo a última captura disponível. Atualização adiada: {reason}",
    "Showing the last available snapshot. Refresh deferred: {reason}",
    "Son kullanılabilir kayıt gösteriliyor. Yenileme ertelendi: {reason}",
    "正在显示最近一次可用快照。更新已推迟：{reason}"
  ],
  "empty": [
    "Nenhum confronto visível no banco para esta semana. No jogo, com o coletor do HUD ativo, abra as telas de escalação e confronto do Desert Storm.",
    "No matches visible in the database for this week. With the HUD collector running, open the Desert Storm roster and matchup screens in the game.",
    "Bu hafta veritabanında görünür maç yok. HUD toplayıcısı çalışırken oyunda Çöl Fırtınası kadro ve eşleşme ekranlarını açın.",
    "数据库中本周暂无可见对阵。请保持HUD采集器运行，并在游戏中打开沙漠风暴阵容和对阵界面。"
  ],
  "match": [
    "Confronto",
    "Match",
    "Karşılaşma",
    "对阵"
  ],
  "roster_at": [
    "Escalação capturada: {roster} | Atualizado: {updated}",
    "Roster captured: {roster} | Updated: {updated}",
    "Kadro kaydı: {roster} | Güncellendi: {updated}",
    "阵容采集：{roster} | 更新：{updated}"
  ],
  "player": [
    "Jogador",
    "Player",
    "Oyuncu",
    "玩家"
  ],
  "hero_power": [
    "Poder de heróis",
    "Hero Power",
    "Kahraman gücü",
    "英雄战力"
  ],
  "army_power": [
    "Poder de tropas",
    "Army Power",
    "Ordu gücü",
    "部队战力"
  ],
  "total_power": [
    "Poder total",
    "Total Power",
    "Toplam güç",
    "总战力"
  ],
  "preferred_periods": [
    "Horários preferidos",
    "Preferred periods",
    "Tercih edilen zaman dilimleri",
    "首选时段"
  ],
  "assigned_period": [
    "Período atribuído",
    "Assigned period",
    "Atanan zaman dilimi",
    "分配时段"
  ],
  "enemy_intel": [
    "Inteligência do adversário",
    "Enemy Intel",
    "Rakip istihbaratı",
    "敌方情报"
  ],
  "alliance": [
    "Aliança",
    "Alliance",
    "İttifak",
    "联盟"
  ],
  "server": [
    "Servidor",
    "Server",
    "Sunucu",
    "服务器"
  ],
  "strength": [
    "Força de matchmaking",
    "Matchmaking strength",
    "Eşleştirme gücü",
    "匹配战力"
  ],
  "coverage": [
    "Cobertura de poder de heróis: {known}/{expected}",
    "Hero Power coverage: {known}/{expected}",
    "Kahraman gücü kapsamı: {known}/{expected}",
    "英雄战力覆盖率：{known}/{expected}"
  ],
  "threat": [
    "Ameaça potencial",
    "Potential threat",
    "Olası tehdit",
    "潜在威胁"
  ],
  "yes": [
    "Sim",
    "Yes",
    "Evet",
    "是"
  ],
  "no": [
    "Não",
    "No",
    "Hayır",
    "否"
  ],
  "capture_rival": [
    "Capture a aliança rival {tag} no servidor {server} no Alliance Intel e atualize os dados do adversário no HUD.",
    "Capture rival alliance {tag} on server {server} in Alliance Intel, then refresh enemy data in the HUD.",
    "Alliance Intel'de {server} sunucusundaki {tag} ittifakını kaydedin, ardından HUD'da rakip verilerini yenileyin.",
    "请在联盟情报中采集{server}服的敌方联盟{tag}，然后在HUD中刷新敌方数据。"
  ],
  "roster_csv": [
    "Exportar escalação CSV",
    "Export roster CSV",
    "Kadroyu CSV olarak indir",
    "导出阵容CSV"
  ],
  "draft": [
    "Rascunho pessoal; não é publicado como plano oficial.",
    "Personal draft; not published as an official plan.",
    "Kişisel taslak; resmî plan olarak yayımlanmaz.",
    "个人草案，不会发布为官方计划。"
  ],
  "absent": [
    "Titulares ausentes",
    "Absent starters",
    "Katılmayan as oyuncular",
    "缺席首发"
  ],
  "blocked": [
    "Objetivos contestados / alternativos",
    "Contested objectives / alternative targets",
    "Çekişmeli hedefler / alternatifler",
    "争夺中的目标／备选目标"
  ],
  "generate": [
    "Gerar plano",
    "Generate plan",
    "Plan oluştur",
    "生成计划"
  ],
  "regenerate": [
    "As configurações mudaram. Gere um novo plano.",
    "Settings changed. Generate a new plan.",
    "Ayarlar değişti. Yeni plan oluşturun.",
    "设置已更改，请重新生成计划。"
  ],
  "role": [
    "Função",
    "Role",
    "Görev",
    "职责"
  ],
  "target": [
    "Objetivo",
    "Target",
    "Hedef",
    "目标"
  ],
  "mobile": [
    "MÓVEL",
    "MOBILE",
    "MOBİL",
    "机动"
  ],
  "plan_csv": [
    "Exportar plano CSV",
    "Export plan CSV",
    "Planı CSV olarak indir",
    "导出计划CSV"
  ],
  "preview": [
    "Visualizar / gerar PNG",
    "Preview / generate PNG",
    "PNG önizle / oluştur",
    "预览／生成PNG"
  ],
  "png_error": [
    "Não foi possível renderizar o plano. Informe o administrador.",
    "The plan could not be rendered. Contact the administrator.",
    "Plan oluşturulamadı. Yöneticiye başvurun.",
    "无法渲染计划，请联系管理员。"
  ],
  "png": [
    "Exportar PNG",
    "Export PNG",
    "PNG indir",
    "导出PNG"
  ],
  "edit_error": [
    "Edição de plano inválida.",
    "Invalid plan edit.",
    "Geçersiz plan düzenlemesi.",
    "计划编辑无效。"
  ],
  "validation": [
    "Plano inválido. Revise funções, objetivos e jogadores.",
    "Invalid plan. Review roles, objectives and players.",
    "Geçersiz plan. Görevleri, hedefleri ve oyuncuları kontrol edin.",
    "计划无效，请检查职责、目标和玩家。"
  ],
  "Unknown objective": [
    "Objetivo desconhecido.",
    "Unknown objective.",
    "Bilinmeyen hedef.",
    "未知目标。"
  ],
  "More than 20 active players": [
    "Mais de 20 jogadores ativos.",
    "More than 20 active players.",
    "20'den fazla aktif oyuncu.",
    "活跃玩家超过20人。"
  ],
  "Exactly two phases required": [
    "São necessárias duas fases.",
    "Exactly two phases required.",
    "Tam iki aşama gerekli.",
    "必须包含两个阶段。"
  ],
  "Invalid active roster": [
    "Escalação ativa inválida.",
    "Invalid active roster.",
    "Geçersiz aktif kadro.",
    "上场阵容无效。"
  ],
  "Active roster changed between phases": [
    "A escalação ativa mudou entre as fases.",
    "Active roster changed between phases.",
    "Aktif kadro aşamalar arasında değişti.",
    "上场阵容在两个阶段之间发生变化。"
  ],
  "Absent or omitted starter": [
    "Titular ausente ou omitido.",
    "Absent or omitted starter.",
    "Eksik veya atlanmış as oyuncu.",
    "首发玩家缺席或被遗漏。"
  ],
  "Invalid role/target": [
    "Função ou objetivo inválido.",
    "Invalid role/target.",
    "Geçersiz görev veya hedef.",
    "职责或目标无效。"
  ],
  "Invalid/closed objective": [
    "Objetivo inválido ou ainda fechado.",
    "Invalid or closed objective.",
    "Geçersiz veya kapalı hedef.",
    "目标无效或尚未开放。"
  ],
  "Duplicate capturer": [
    "Mais de um capturador no mesmo objetivo.",
    "Duplicate capturer.",
    "Aynı hedefte birden fazla ele geçiren oyuncu.",
    "同一目标有重复占领者。"
  ],
  "Reserve deployed twice": [
    "Reserva escalado duas vezes.",
    "Reserve deployed twice.",
    "Yedek oyuncu iki kez görevlendirildi.",
    "替补重复上场。"
  ],
  "Invalid reserve list": [
    "Lista de reservas inválida.",
    "Invalid reserve list.",
    "Geçersiz yedek listesi.",
    "替补名单无效。"
  ],
  "DS-CONFIG-MISSING": [
    "Configuração de leitura ausente.",
    "Reader configuration missing.",
    "Okuyucu yapılandırması eksik.",
    "缺少读取配置。"
  ],
  "DS-DRIVER": [
    "Driver PostgreSQL indisponível.",
    "PostgreSQL driver unavailable.",
    "PostgreSQL sürücüsü kullanılamıyor.",
    "PostgreSQL驱动不可用。"
  ],
  "DS-AUTH": [
    "Credencial de leitura recusada.",
    "Reader login rejected.",
    "Okuyucu oturumu reddedildi.",
    "读取凭据被拒绝。"
  ],
  "DS-HTTP": [
    "Erro da API de leitura.",
    "Reader API error.",
    "Okuyucu API hatası.",
    "读取API错误。"
  ],
  "DS-PERMISSION": [
    "Leitor sem permissão para os dados.",
    "Reader lacks data permission.",
    "Okuyucunun veri izni yok.",
    "读取账户没有数据权限。"
  ],
  "DS-SCHEMA": [
    "Estrutura de dados indisponível.",
    "Database schema unavailable.",
    "Veritabanı şeması kullanılamıyor.",
    "数据库结构不可用。"
  ],
  "DS-TLS": [
    "Não foi possível validar o certificado TLS.",
    "TLS certificate validation failed.",
    "TLS sertifikası doğrulanamadı.",
    "TLS证书验证失败。"
  ],
  "DS-NETWORK": [
    "Conexão com o banco indisponível.",
    "Database connection unavailable.",
    "Veritabanı bağlantısı kullanılamıyor.",
    "数据库连接不可用。"
  ],
  "DS-TIMEOUT": [
    "Consulta excedeu o tempo permitido.",
    "Query timed out.",
    "Sorgu zaman aşımına uğradı.",
    "查询超时。"
  ],
  "DS-CONFIG-OR-RESPONSE": [
    "Configuração ou resposta inválida.",
    "Invalid configuration or response.",
    "Geçersiz yapılandırma veya yanıt.",
    "配置或响应无效。"
  ],
  "DS-DAILY-LIMIT": [
    "Limite diário de consultas atingido; os dados serão renovados no próximo dia UTC.",
    "Daily read limit reached; refresh resumes next UTC day.",
    "Günlük sorgu sınırına ulaşıldı; yenileme sonraki UTC gününde sürer.",
    "已达到每日查询上限，将在下一个UTC日恢复更新。"
  ],
  "DS-TOO-LARGE": [
    "Resposta excedeu o limite de tamanho.",
    "Response exceeds the size limit.",
    "Yanıt boyut sınırını aştı.",
    "响应超过大小限制。"
  ],
  "DS-WEEK-CHANGED": [
    "A semana mudou; consulte novamente.",
    "The weekly cutoff passed; retry.",
    "Haftalık dönem değişti; tekrar deneyin.",
    "每周截止时间已过，请重试。"
  ],
  "DS-UNKNOWN": [
    "Consulta indisponível; informe o administrador.",
    "Reader unavailable; contact the administrator.",
    "Okuyucu kullanılamıyor; yöneticiye başvurun.",
    "读取服务不可用，请联系管理员。"
  ],
  "png_pil": [
    "Pillow indisponível. O administrador deve verificar as dependências do site.",
    "Pillow is unavailable. The administrator must check deployment dependencies.",
    "Pillow kullanılamıyor. Yönetici dağıtım bağımlılıklarını kontrol etmelidir.",
    "Pillow不可用，请管理员检查部署依赖。"
  ],
  "png_font": [
    "As fontes multilíngues não estão instaladas na hospedagem. O administrador deve verificar a instalação das dependências Linux.",
    "Multilingual fonts are missing from the hosting environment. The administrator should check Linux dependency installation.",
    "Sunucuda çok dilli yazı tipleri eksik. Yönetici Linux bağımlılıklarının kurulumunu kontrol etmelidir.",
    "托管环境缺少多语言字体，请管理员检查Linux依赖安装。"
  ]
}


def ui(language, key, **values):
    index = LANGS.index(language) if language in LANGS else 1
    return LABELS[key][index].format(**values)


def validation_label(language, error):
    key = str(error)
    return ui(language, key if key in LABELS else "validation")


def diagnostic_label(language, code):
    key = code if code in LABELS and code.startswith("DS-") else "DS-UNKNOWN"
    return key + ": " + ui(language, key)
