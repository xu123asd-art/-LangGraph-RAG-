def classify_question(question:str) -> str:
    """
    根据用户输入的问题，判断问题属于哪一类。
    当前是一个简单的分类器，根据关键词进行分类。
    """
    order_keywords = ["订单","付款","支付","购买","下单","没显示"]
    refund_keywords = ["退款","退钱","取消订单","退货","售后"]
    account_keywords = ["登录","账号","密码","验证码","注册"]
    technical_keywords = ["播放","加载","打不开","卡住","报错","技术问题","黑屏","按钮","页面"]
    if any(keyword in question for keyword in order_keywords):
        return "订单问题"
    if any(keyword in question for keyword in refund_keywords):
        return "退款问题"
    if any(keyword in question for keyword in account_keywords):
        return "账号问题"
    if any(keyword in question for keyword in technical_keywords):
        return "技术问题"
    return "通用问题"                  