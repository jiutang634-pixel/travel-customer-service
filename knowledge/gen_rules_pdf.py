"""生成旅游平台规则知识库 PDF（供 knowledge_chunks 入库使用）。"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

OUTPUT = Path(__file__).resolve().parent / "旅游平台服务规则.pdf"

SECTIONS: list[tuple[str, list[str]]] = [
    ("一、酒店退改规则", [
        "1. 入住日前 24 小时（含）以上取消，可免费全额退款。",
        "2. 入住日前 24 小时内取消，收取首晚房费作为违约金，其余房费退还。",
        "3. 入住日当天 18:00 之后取消或未入住（No-Show），不予退款。",
        "4. 特价房、不可取消房型以下单页标注的退改政策为准。",
        "5. 同一订单多间房，按整单统一计算退改时间。",
    ]),
    ("二、景区门票退改规则", [
        "1. 门票未使用且未过期，可在游玩日期当天 23:59 前申请退款，全额退还。",
        "2. 已过游玩日期且未使用的门票，不支持退款。",
        "3. 已入园或已核销的门票，不支持退款。",
        "4. 景区临时闭园导致无法入园，平台全额退款，无需用户申请。",
        "5. 实名制景区门票一旦下单，不支持修改出行人，只能退订后重新下单。",
    ]),
    ("三、机票退改规则", [
        "1. 机票退改按所购舱位对应的航空公司规则执行，平台不额外收费。",
        "2. 特价舱位可能不支持退票，仅退还机建燃油费，具体以订单退改说明为准。",
        "3. 航班延误或取消，用户可申请非自愿退票，免收退票手续费。",
        "4. 改签需在航班起飞前办理，起飞后不能改签。",
    ]),
    ("四、火车票退改规则", [
        "1. 火车票退票按铁路部门规则执行：开车前 8 天以上退票免手续费。",
        "2. 开车前 48 小时以上、不足 8 天退票，收取 5% 退票费。",
        "3. 开车前 24 小时以上、不足 48 小时退票，收取 10% 退票费。",
        "4. 开车前不足 24 小时退票，收取 20% 退票费。",
        "5. 开车后不予退票，可在开车后当日改签一次。",
    ]),
    ("五、退款到账时效", [
        "1. 微信、支付宝渠道退款，审核通过后 1-3 个工作日到账。",
        "2. 银行卡支付退款，审核通过后 3-7 个工作日到账。",
        "3. 会员积分抵扣部分，退款时积分原路退回账户。",
        "4. 优惠券在退款时按券面规则决定是否退回，已过期优惠券不退回。",
    ]),
    ("六、发票与凭证", [
        "1. 订单完成后 30 天内可申请电子发票，超期不支持补开。",
        "2. 支持开具个人发票与企业增值税普通发票、专用发票。",
        "3. 发票金额以实付金额为准，不含积分抵扣部分。",
        "4. 已开具发票的订单如发生退款，需先退回发票再办理退款。",
    ]),
    ("七、会员与积分规则", [
        "1. 会员等级分为普通、银卡、金卡、铂金，按成长值判定。",
        "2. 每消费 1 元累计 1 点成长值，成长值 12 个月内有效。",
        "3. 积分可在下单时抵扣现金，100 积分抵 1 元。",
        "4. 取消订单或退款成功后，抵扣的积分原路退回，消费获得的积分相应扣减。",
        "5. 积分不能提现，不能转让给其他账户。",
    ]),
    ("八、入住与入园须知", [
        "1. 酒店入住时间一般为 14:00 之后，退房时间为 12:00 之前。",
        "2. 入住需提供出行人有效身份证件，未成年人需由监护人陪同。",
        "3. 景区需按预约时段入园，逾期无法入园。",
        "4. 特殊人群（儿童、老人、学生、军人）凭有效证件现场核验优惠资格。",
    ]),
]


def build_pdf() -> Path:
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    canvas_obj = canvas.Canvas(str(OUTPUT), pagesize=A4)
    width, height = A4

    y = height - 60
    canvas_obj.setFont("STSong-Light", 18)
    canvas_obj.drawString(60, y, "旅游平台服务规则")
    y -= 40

    for title, lines in SECTIONS:
        canvas_obj.setFont("STSong-Light", 13)
        canvas_obj.drawString(60, y, title)
        y -= 22

        canvas_obj.setFont("STSong-Light", 10)
        for line in lines:
            if y < 60:
                canvas_obj.showPage()
                canvas_obj.setFont("STSong-Light", 10)
                y = height - 60
            canvas_obj.drawString(70, y, line)
            y -= 18
        y -= 10

    canvas_obj.save()
    return OUTPUT


if __name__ == "__main__":
    path = build_pdf()
    print(f"已生成: {path}  大小: {path.stat().st_size} 字节")
