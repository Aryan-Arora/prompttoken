import AppKit
import AuthenticationServices
import Security

/// Signs in with the user's browser and keeps the key for this Mac in the Keychain.
///
/// The browser opens the "Connect this Mac" page on toksnip.com. The user signs in there and presses
/// Connect, and macOS hands the answer only to the app that asked. The answer must carry the one-time
/// code made here, so a page opened by anything else cannot connect this Mac to another account.
@MainActor
final class AccountConnection: NSObject, ASWebAuthenticationPresentationContextProviding {
    struct Credentials: Codable {
        let key: String
        let email: String
    }

    enum Outcome {
        case connected(Credentials)
        case cancelled
        case failed(String)
    }

    private static let page = "https://toksnip.com/account"
    private static let scheme = "toksnip"
    private static let service = "com.toksnip.app.account"
    private var session: ASWebAuthenticationSession?

    func signIn(completion: @escaping @MainActor (Outcome) -> Void) {
        guard session == nil else { return }
        var bytes = [UInt8](repeating: 0, count: 32)
        guard SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes) == errSecSuccess,
              var page = URLComponents(string: Self.page) else {
            completion(.failed("Toksnip could not start the sign-in. Try again."))
            return
        }
        let state = bytes.map { String(format: "%02x", $0) }.joined()
        page.queryItems = [
            URLQueryItem(name: "connect", value: "mac"),
            URLQueryItem(name: "state", value: state),
            URLQueryItem(name: "name", value: String((Host.current().localizedName ?? "Mac").prefix(40))),
        ]
        guard let url = page.url else { return }
        let session = ASWebAuthenticationSession(url: url, callbackURLScheme: Self.scheme) { @Sendable [weak self] answer, error in
            Task { @MainActor [weak self] in
                self?.session = nil
                completion(Self.outcome(answer, error, state: state))
            }
        }
        session.presentationContextProvider = self
        self.session = session
        if !session.start() {
            self.session = nil
            completion(.failed("Toksnip could not open your browser. Try again."))
        }
    }

    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        NSApp.mainWindow ?? NSApp.windows.first ?? ASPresentationAnchor()
    }

    private static func outcome(_ answer: URL?, _ error: Error?, state: String) -> Outcome {
        if let error = error as? ASWebAuthenticationSessionError, error.code == .canceledLogin { return .cancelled }
        guard error == nil, let answer, answer.host == "connected",
              let items = URLComponents(url: answer, resolvingAgainstBaseURL: false)?.queryItems else {
            return .failed("The sign-in did not finish. Try again.")
        }
        func value(_ name: String) -> String { items.first { $0.name == name }?.value ?? "" }
        guard value("state") == state, value("key").hasPrefix("tks_") else {
            return .failed("The answer did not match this sign-in, so Toksnip ignored it. Try again.")
        }
        return .connected(Credentials(key: value("key"), email: value("email")))
    }

    // MARK: - Keychain

    private static var item: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
         kSecAttrAccount as String: "toksnip.com"]
    }

    static func load() -> Credentials? {
        var query = item
        query[kSecReturnData as String] = true
        var found: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &found) == errSecSuccess, let data = found as? Data else { return nil }
        return try? JSONDecoder().decode(Credentials.self, from: data)
    }

    /// Returns false when the Keychain refuses; the sign-in then lasts until the app quits.
    @discardableResult
    static func save(_ credentials: Credentials) -> Bool {
        guard let data = try? JSONEncoder().encode(credentials) else { return false }
        forget()
        var query = item
        query[kSecValueData as String] = data
        query[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        return SecItemAdd(query as CFDictionary, nil) == errSecSuccess
    }

    static func forget() { SecItemDelete(item as CFDictionary) }
}
