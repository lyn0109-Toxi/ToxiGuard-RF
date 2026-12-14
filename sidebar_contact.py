"""Public developer contact and feedback links shared by every RF workspace."""
import streamlit as st

from rf_i18n import bi


DEVELOPER_NAME = "Youngnam Lee"
FEEDBACK_EMAIL = "lyn0109@gmail.com"
FEEDBACK_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSctRWBYTIbv7qcZlvpqoE5KhuwIJhk91EVQ-WA6uuj1OM0vzQ/viewform"
FEEDBACK_EMAIL_URL = f"mailto:{FEEDBACK_EMAIL}?subject=ToxiGuard%20RF%20Feedback"
FEEDBACK_GMAIL_URL = f"https://mail.google.com/mail/?view=cm&fs=1&to={FEEDBACK_EMAIL}&su=ToxiGuard%20RF%20Feedback"


def render_sidebar_contact() -> None:
    """Append contact details after the current workspace's sidebar controls."""
    with st.sidebar:
        st.divider()
        with st.container(key="rf_sidebar_contact"):
            st.markdown("### " + bi("Developer & feedback", "개발자 · 피드백"))
            st.caption(bi(f"Developed by {DEVELOPER_NAME} · ToxiGuard",
                          f"개발·운영: {DEVELOPER_NAME} · ToxiGuard"))
            st.caption(f"[{FEEDBACK_EMAIL}]({FEEDBACK_EMAIL_URL})")
            st.link_button(bi("Send feedback ↗", "피드백 보내기 ↗"),
                           FEEDBACK_FORM_URL, width="stretch")
            open_email = st.button(bi("Email the developer", "이메일 문의"),
                                   key="rf_open_developer_email", width="stretch")
            st.caption(bi("Share suggestions or report an issue through our Google Form.",
                          "Google Form으로 사용 의견과 오류 제보를 보내주세요."))

    if open_email:
        render_email_contact_dialog()


def render_email_contact_dialog() -> None:
    """Open the in-app contact window before choosing an email service."""
    @st.dialog(bi("Email the developer", "이메일 문의"))
    def contact_window() -> None:
        st.write(bi("Send your inquiry to the address below.",
                    "아래 주소로 문의를 보내주세요."))
        st.code(FEEDBACK_EMAIL, language=None)
        st.link_button(bi("Compose in Gmail ↗", "Gmail에서 이메일 작성 ↗"),
                       FEEDBACK_GMAIL_URL, type="primary", width="stretch")
        st.link_button(bi("Open default email app", "기본 메일 앱에서 작성"),
                       FEEDBACK_EMAIL_URL, width="stretch")
        st.caption(bi(
            "Gmail opens in a new tab and may ask you to sign in. You can also copy the address into your preferred email service.",
            "Gmail은 새 탭에서 열리며 로그인이 필요할 수 있습니다. 주소를 복사해 사용하시는 이메일에서도 보낼 수 있습니다.",
        ))

    contact_window()
